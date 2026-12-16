#!/usr/bin/env python3
"""Import a note.com export ZIP into the Knowledge Archive.

    python archive/tools/note_import.py preview          # dry run, nothing public changes
    python archive/tools/note_import.py apply            # write public data, sync images, rebuild
    python archive/tools/note_import.py rollback         # restore the state before the last apply
    python archive/tools/note_import.py status
    python archive/tools/note_import.py review approve|hold|clear <note_id>...

The newest *.zip in the imports directory is used (override with --zip). The ZIP
is only read. Raw XML, drafts, quarantined articles, snapshots and logs stay in
the private directory beside the ZIPs and never enter Git or docs/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import shutil
import sys
import tarfile
import tempfile
import os
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
import wxr  # noqa: E402
from sanitize import sanitize  # noqa: E402

SCHEMA = 1
MOJIBAKE = re.compile(r"\ufffd|[\u0080-\u009f]|Ã[\u0080-\u00bf]|ã[\u0080-\u00bf]{1,2}|â€")


def now_stamp() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def find_zip(imports: pathlib.Path, explicit: str | None) -> pathlib.Path:
    if explicit:
        path = pathlib.Path(explicit)
        if not path.is_file():
            raise SystemExit(f"ZIP not found: {path}")
        return path
    zips = sorted((p for p in imports.glob("*.zip") if p.is_file()), key=lambda p: (p.stat().st_mtime, p.name))
    if not zips:
        raise SystemExit(f"No export ZIP in {imports}. Put the note export there or pass --zip.")
    return zips[-1]


# ---------------------------------------------------------------- access check

def verify_on_note(note_id: str, timeout: float = 20.0) -> dict:
    """Ask note.com whether the article is free and public. Anything unclear is 'unknown'."""
    url = f"https://note.com/api/v3/notes/{note_id}"
    request = urllib.request.Request(url, headers={"User-Agent": "knowledge-archive-importer/1.0", "Accept": "application/json"})
    checked = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        result = "restricted" if error.code in (403, 404, 410) else "unknown"
        return {"result": result, "reason": f"http_{error.code}", "checked_at": checked}
    except Exception as error:  # network, TLS, JSON
        return {"result": "unknown", "reason": f"error:{type(error).__name__}", "checked_at": checked}
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        return {"result": "unknown", "reason": "unexpected_response", "checked_at": checked}
    facts = {key: data.get(key) for key in ("status", "price", "is_limited", "can_read", "is_membership_connected", "disable_comment", "type") if key in data}
    reasons = []
    if (not isinstance(data.get("status"), str) or type(data.get("price")) is not int
            or any(type(data.get(key)) is not bool for key in ("is_limited", "can_read", "is_membership_connected"))):
        return {"result": "unknown", "reason": "incomplete_access_metadata", "facts": facts, "checked_at": checked}
    if data.get("status") not in ("published",):
        reasons.append(f"status={data.get('status')}")
    if data["price"]:
        reasons.append(f"price={data.get('price')}")
    for flag in ("is_limited", "is_membership_connected", "is_trial"):
        if data.get(flag):
            reasons.append(flag)
    if data.get("can_read") is False:
        reasons.append("cannot_read")
    return {"result": "restricted" if reasons else "public", "reason": ",".join(reasons), "facts": facts, "checked_at": checked}


def decide_access(item: dict, review: dict, access_cache: dict, assume_public: bool) -> tuple[bool, str]:
    """Return (publishable, basis). Unconfirmed articles are quarantined, never published."""
    decision = review.get(item["id"])
    if decision == "hold":
        return False, "held_by_owner"
    if item["post_password"]:
        return False, "password_protected"
    cached = access_cache.get(item["id"])
    if cached and cached.get("source_hash") == item["source_hash"]:
        if cached["result"] == "restricted":
            return False, "restricted_on_note:" + cached.get("reason", "")
        if cached["result"] == "public" and cached.get("zip_sha256") == item["zip_sha256"] and decision != "approved":
            return True, "verified_on_note"
    if decision == "approved":
        return True, "approved_by_owner"
    if assume_public:
        return True, "assumed_public"
    return False, "unverified"


# ---------------------------------------------------------------- planning

def load_export(zip_path: pathlib.Path, private: pathlib.Path) -> dict:
    zip_sha = common.sha256_file(zip_path)
    raw_dir = private / "raw" / zip_sha[:16]
    names = wxr.safe_extract(zip_path, raw_dir)
    xml_paths = [raw_dir / n for n in names if n.lower().endswith(".xml") and "/" not in n]
    if not xml_paths:
        raise SystemExit("The ZIP has no XML export at its top level.")
    cfg = common.config()
    parsed = wxr.parse_export(xml_paths, cfg["timezone_offset_hours"])
    assets = {name[7:]: raw_dir / name for name in names if name.startswith("assets/") and name.count("/") == 1}
    return {"zip": zip_path, "zip_sha256": zip_sha, "raw_dir": raw_dir, "parsed": parsed, "assets": assets}


def build_plan(export: dict, private: pathlib.Path, assume_public: bool, verify: bool, on_unpublished: str, on_missing: str,
               owner_choices: dict | None = None) -> dict:
    parsed = export["parsed"]
    all_items = parsed["items"]
    items, duplicates = wxr.dedupe(all_items)
    review = common.read_json(private / "review.json", {})
    if owner_choices:
        review.update(owner_choices)
    access_cache = common.read_json(private / "note_access.json", {})
    manifest = common.read_json(common.CONTENT / "manifest.json", {"schema": SCHEMA, "articles": {}})
    # Author-managed entries survive even a complete note import with --on-missing remove.
    managed = {k for k, v in manifest.get("articles", {}).items() if v.get("managed")}
    known = {k: v for k, v in manifest.get("articles", {}).items() if k not in managed}

    for item in items:
        item["source_hash"] = common.sha256_bytes((item["title"] + "\n" + item["raw_html"]).encode("utf-8"))
        item["zip_sha256"] = export["zip_sha256"]

    candidates = [i for i in items if i["id"] not in managed and i["status"] == "publish" and i["post_type"] == "post" and wxr.ID_PATTERN.match(i["id"])]
    candidate_ids = {i["id"] for i in candidates}
    private_items = [i for i in items if i["id"] not in candidate_ids]

    verify_log = {"checked": 0, "skipped": 0, "failed": 0}
    if verify:
        pending = [i for i in candidates if not i["post_password"] and review.get(i["id"]) not in ("approved", "hold")
                   and (access_cache.get(i["id"], {}).get("zip_sha256") != export["zip_sha256"]
                        or access_cache.get(i["id"], {}).get("result") not in ("public", "restricted"))]
        for index, item in enumerate(pending):
            result = verify_on_note(item["id"])
            if result["result"] == "unknown" and index == 0 and result["reason"].startswith("error:"):
                verify_log["failed"] = len(pending)
                print(f"note.com is not reachable ({result['reason']}); skipping verification.", file=sys.stderr)
                break
            result["source_hash"] = item["source_hash"]
            result["zip_sha256"] = export["zip_sha256"]
            access_cache[item["id"]] = result
            verify_log["checked"] += 1
            if index % 25 == 24:
                common.write_json(private / "note_access.json", access_cache)
                print(f"  verified {index + 1}/{len(pending)} on note.com", file=sys.stderr)
            time.sleep(0.4)
        common.write_json(private / "note_access.json", access_cache)
        verify_log["skipped"] = len(candidates) - len(pending)

    public, quarantined = [], []
    for item in candidates:
        ok, basis = decide_access(item, review, access_cache, assume_public)
        item["access_basis"] = basis
        (public if ok else quarantined).append(item)

    problems = list(parsed["problems"])
    referenced: dict[str, list[str]] = {}
    for item in public:
        clean = sanitize(item["raw_html"])
        item["clean"] = clean
        if not clean["text_preserved"]:
            problems.append({"kind": "text_changed_by_sanitizer", "id": item["id"]})
        if not item["title"].strip():
            problems.append({"kind": "empty_title", "id": item["id"]})
        if not clean["text"].strip() and not clean["images"]:
            problems.append({"kind": "empty_body", "id": item["id"]})
        if MOJIBAKE.search(item["title"] + clean["text"]):
            problems.append({"kind": "possible_mojibake", "id": item["id"]})
        if not item["published"]:
            problems.append({"kind": "missing_date", "id": item["id"]})
        for image in clean["images"]:
            if image["kind"] == "local":
                referenced.setdefault(image["file"], []).append(item["id"])
                if image["file"] not in export["assets"]:
                    problems.append({"kind": "missing_image", "id": item["id"], "file": image["file"]})

    # Images: only files referenced by public articles are ever copied.
    hashes: dict[str, list[str]] = {}
    for name in referenced:
        if name in export["assets"]:
            hashes.setdefault(common.sha256_file(export["assets"][name]), []).append(name)
    duplicate_images = sorted(sorted(group) for group in hashes.values() if len(group) > 1)
    file_hash = {name: digest for digest, group in hashes.items() for name in group}
    existing_media = {p.name for p in common.MEDIA.iterdir() if p.is_file()} if common.MEDIA.is_dir() else set()
    media_add, media_update = [], []
    for name, digest in sorted(file_hash.items()):
        target = common.MEDIA / name
        if not target.exists():
            media_add.append(name)
        elif common.sha256_file(target) != digest:
            media_update.append(name)

    # WXR generates fresh name UUIDs on paragraphs and figures. A new ZIP is
    # retained byte-for-byte, but identical normalized records keep their signed hash.
    for item in public:
        key = item["id"]
        if key in known and known[key]["source_hash"] != item["source_hash"]:
            old = common.read_json(common.ARTICLES / (key + ".json"), {})
            normalized = article_record(item)
            if (old.get("source_hash") == known[key]["source_hash"] and
                    all(old.get(k) == v for k, v in normalized.items()
                        if k not in {"source_hash", "access_basis"})):
                item["source_hash"] = old["source_hash"]
    public_ids = {i["id"] for i in public}
    new = sorted(i["id"] for i in public if i["id"] not in known)
    updated = sorted(i["id"] for i in public if i["id"] in known and known[i["id"]]["source_hash"] != i["source_hash"])
    unchanged = sorted(i["id"] for i in public if i["id"] in known and known[i["id"]]["source_hash"] == i["source_hash"])
    export_ids = {i["id"] for i in items}
    missing = sorted(k for k in known if k not in export_ids)
    by_id = {i["id"]: i for i in items}
    unpublished = sorted(k for k in known if k in export_ids and k not in public_ids)
    unpublished_detail = [{"id": k, "export_status": by_id[k]["status"], "reason": by_id[k].get("access_basis", "status")} for k in unpublished]

    remove = set()
    blocking = []
    if duplicates:
        states = {}
        for row in all_items:
            states.setdefault(row["id"], set()).add((row["status"], row["post_type"], bool(row["post_password"])))
        if any(len(values) > 1 for values in states.values()):
            blocking.append("Duplicate records disagree about the publication state. Check the export before applying.")
    if unpublished:
        if on_unpublished == "withdraw":
            remove |= set(unpublished)
        else:
            blocking.append(f"{len(unpublished)} published article(s) are no longer public in the export. Re-run with --on-unpublished withdraw.")
    if missing and on_missing == "remove":
        remove |= set(missing)

    kept_ids = (set(known) - remove) | public_ids | managed
    still_referenced = set(referenced)
    for kept in kept_ids - public_ids:
        article = common.read_json(common.ARTICLES / f"{kept}.json", {})
        still_referenced |= set(article.get("images", []))
    media_remove = sorted(existing_media - still_referenced)

    status_counts: dict[str, int] = {}
    for item in all_items:
        status_counts[item["status"]] = status_counts.get(item["status"], 0) + 1

    return {
        "managed": sorted(managed), "export": export, "items": items, "public": public, "quarantined": quarantined, "private_items": private_items,
        "manifest": manifest, "duplicates": duplicates, "problems": problems, "file_hash": file_hash,
        "new": new, "updated": updated, "unchanged": unchanged, "missing": missing, "unpublished": unpublished_detail,
        "remove": sorted(remove), "blocking": blocking, "media_add": media_add, "media_update": media_update,
        "media_remove": media_remove, "duplicate_images": duplicate_images, "verify_log": verify_log,
        "summary": {
            "zip_name": export["zip"].name, "zip_sha256": export["zip_sha256"],
            "exported_at": parsed["channel"].get("exported_at", ""),
            "items_in_xml": len(all_items), "unique_ids": len(items), "duplicate_ids": len(duplicates),
            "status_counts": dict(sorted(status_counts.items())),
            "publish_candidates": len(candidates), "public": len(public), "quarantined": len(quarantined),
            "not_public_in_export": len(private_items),
            "images_in_zip": len(export["assets"]), "images_referenced_by_public": len(referenced),
            "images_missing": sum(1 for p in problems if p["kind"] == "missing_image"),
            "external_images": sum(1 for i in public for img in i["clean"]["images"] if img["kind"] == "external"),
            "embeds": sum(len(i["clean"]["embeds"]) for i in public),
            "date_range": [min((i["published_local"] for i in items if i["published_local"]), default=""),
                           max((i["published_local"] for i in items if i["published_local"]), default="")],
            "new": len(new), "updated": len(updated), "unchanged": len(unchanged), "missing_from_export": len(missing),
            "no_longer_public": len(unpublished), "to_remove": len(remove),
            "media_add": len(media_add), "media_update": len(media_update), "media_remove": len(media_remove),
            "problems": len(problems),
        },
    }


def access_breakdown(plan: dict) -> dict:
    out: dict[str, int] = {}
    for item in plan["public"] + plan["quarantined"]:
        key = item["access_basis"].split(":")[0]
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


def report_text(plan: dict, mode: str) -> str:
    s = plan["summary"]
    lines = [
        f"# note import — {mode}", "",
        f"- ZIP: {s['zip_name']} (sha256 {s['zip_sha256'][:16]}…), exported {s['exported_at']}",
        f"- Items in XML: {s['items_in_xml']} (unique IDs {s['unique_ids']}, duplicate IDs {s['duplicate_ids']})",
        f"- Status in export: {s['status_counts']}",
        f"- Publish candidates: {s['publish_candidates']} → public {s['public']}, quarantined for access review {s['quarantined']}",
        f"- Access basis: {access_breakdown(plan)}",
        f"- Kept private (drafts etc.): {s['not_public_in_export']}",
        f"- Period: {s['date_range'][0]} — {s['date_range'][1]}",
        f"- Images: {s['images_in_zip']} in ZIP, {s['images_referenced_by_public']} used by public articles, {s['images_missing']} missing, {s['external_images']} external, {len(plan['duplicate_images'])} duplicate group(s)",
        f"- Embeds turned into links: {s['embeds']}",
        "", "## Difference from the published archive", "",
        f"- New: {s['new']}", f"- Updated (content hash changed): {s['updated']}", f"- Unchanged: {s['unchanged']}",
        f"- Missing from this export (kept unless --on-missing remove): {s['missing_from_export']}",
        f"- No longer public in this export: {s['no_longer_public']}",
        f"- Articles to remove in this run: {s['to_remove']}",
        f"- Images: +{s['media_add']} / ~{s['media_update']} / -{s['media_remove']}",
    ]
    for label, ids in (("New", plan["new"]), ("Updated", plan["updated"]), ("Missing from export", plan["missing"])):
        if ids:
            lines += ["", f"### {label}", ""] + [f"- {i}" for i in ids[:200]] + ([f"- … {len(ids) - 200} more"] if len(ids) > 200 else [])
    if plan["unpublished"]:
        lines += ["", "### No longer public", ""] + [f"- {u['id']} ({u['export_status']}, {u['reason']})" for u in plan["unpublished"]]
    if plan["quarantined"]:
        lines += ["", "## Quarantined (not published; confirm with `review approve <id>`)", ""]
        lines += [f"- {i['id']} — {i['access_basis']} — {i['title']}" for i in plan["quarantined"][:1000]]
    if plan["problems"]:
        lines += ["", "## Problems", ""] + [f"- {json.dumps(p, ensure_ascii=False)}" for p in plan["problems"][:500]]
    if plan["duplicate_images"]:
        lines += ["", "## Identical images under different names", ""] + [f"- {', '.join(g)}" for g in plan["duplicate_images"][:100]]
    if plan["blocking"]:
        lines += ["", "## Decisions needed before apply", ""] + [f"- {b}" for b in plan["blocking"]]
    return "\n".join(lines) + "\n"


def write_private_records(plan: dict, private: pathlib.Path, stamp: str, mode: str) -> pathlib.Path:
    """Detailed log (includes draft titles) — private directory only."""
    logs = private / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    report = logs / f"{stamp}-{mode}.md"
    report.write_text(report_text(plan, mode), encoding="utf-8")
    slim = lambda i: {k: i.get(k) for k in ("id", "title", "status", "published_local", "modified_local", "source_hash", "access_basis", "source_url")}
    common.write_json(logs / f"{stamp}-{mode}.json", {
        "mode": mode, "stamp": stamp, "summary": plan["summary"], "access": access_breakdown(plan),
        "new": plan["new"], "updated": plan["updated"], "missing": plan["missing"], "unpublished": plan["unpublished"],
        "removed": plan["remove"], "problems": plan["problems"], "duplicates": plan["duplicates"],
        "media": {"add": plan["media_add"], "update": plan["media_update"], "remove": plan["media_remove"]},
        "quarantined": [slim(i) for i in plan["quarantined"]], "private": [slim(i) for i in plan["private_items"]],
    })
    # Non-public bodies are kept for the owner's reference, outside Git.
    for folder, group in (("drafts", plan["private_items"]), ("quarantine", plan["quarantined"])):
        target = private / folder
        if target.exists():
            shutil.rmtree(target)
        for item in group:
            key = item["id"]
            if not wxr.ID_PATTERN.fullmatch(key):
                key = "invalid-" + common.sha256_bytes(key.encode("utf-8"))
            common.write_json(target / f"{key}.json", {k: v for k, v in item.items() if k != "clean"})
    return report


# ---------------------------------------------------------------- apply / rollback

def article_record(item: dict) -> dict:
    clean = item["clean"]
    return {
        "id": item["id"], "title": item["title"], "source_url": item["source_url"],
        "published": item["published"], "published_local": item["published_local"],
        "modified": item["modified"], "modified_local": item["modified_local"],
        "source_hash": item["source_hash"], "access_basis": item["access_basis"].split(":")[0],
        "headings": clean["headings"],
        "images": sorted({img["file"] for img in clean["images"] if img["kind"] == "local"}),
        "external_images": sorted({img["url"] for img in clean["images"] if img["kind"] == "external"}),
        "links": clean["links"], "embeds": clean["embeds"], "removed_markup": clean["removed"],
        "html": clean["html"],
    }


def snapshot(plan: dict, private: pathlib.Path, stamp: str) -> pathlib.Path:
    folder = private / "snapshots" / stamp
    folder.mkdir(parents=True, exist_ok=True)
    with tarfile.open(folder / "content.tar.gz", "w:gz") as tar:
        if common.CONTENT.exists():
            tar.add(common.CONTENT, arcname=common.CONTENT.name)
    # Preserve editable translations and their full history before a changed
    # source can start a fresh queue record. Unaffected articles stay in place.
    edition_work = common.REPO / "_archive_private" / "edition-work"
    for nid in set(plan["updated"]) | set(plan["remove"]):
        for stream in ("direct", "abstracts"):
            current = edition_work / stream / (nid + ".json")
            if current.is_file():
                dest = folder / "edition-work" / stream / current.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(current, dest)
    saved = folder / "media"
    for name in plan["media_update"] + plan["media_remove"]:
        saved.mkdir(exist_ok=True)
        shutil.copy2(common.MEDIA / name, saved / name)
    common.write_json(folder / "meta.json", {"stamp": stamp, "media_added": plan["media_add"], "media_saved": plan["media_update"] + plan["media_remove"], "zip_sha256": plan["summary"]["zip_sha256"]})
    return folder


def preserve_original(source: pathlib.Path, expected: str, private: pathlib.Path) -> pathlib.Path:
    """Keep every export byte, including original XML metadata and image files, locally."""
    folder = private / "originals"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (expected + ".zip")
    if not dest.exists():
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            stage = pathlib.Path(tmp.name)
            try:
                with source.open("rb") as src:
                    shutil.copyfileobj(src, tmp)
            except Exception:
                tmp.close()
                stage.unlink(missing_ok=True)
                raise
        try:
            if common.sha256_file(stage) != expected:
                raise ValueError("Original export changed during copy")
            try:
                if os.name == "nt":
                    # Windows rename never replaces an existing file and also works on FAT.
                    os.rename(stage, dest)
                else:
                    os.link(stage, dest)
            except FileExistsError:
                pass
        finally:
            stage.unlink(missing_ok=True)
    if common.sha256_file(dest) != expected:
        raise ValueError("Stored original failed its SHA-256 check")
    return dest


def apply(plan: dict, private: pathlib.Path, stamp: str) -> None:
    preserve_original(plan["export"]["zip"], plan["export"]["zip_sha256"], private)
    snapshot(plan, private, stamp)
    manifest = plan["manifest"]
    articles = manifest.setdefault("articles", {})
    for note_id in plan["remove"]:
        (common.ARTICLES / f"{note_id}.json").unlink(missing_ok=True)
        articles.pop(note_id, None)
    # Raw versions live in the immutable ZIP vault. The rollback snapshot also
    # contains these derivatives. Drop copies that belong to an old public edition.
    obsolete = set(plan["remove"]) | set(plan["updated"])
    policy_path=common.CONTENT / "edition-policy.json"
    policy=common.read_json(policy_path)
    if plan["remove"] and policy:
        for group in ("pilot","literary"):
            policy[group]=[nid for nid in policy.get(group,[]) if nid not in plan["remove"]]
        common.write_json(policy_path,policy)
    for note_id in obsolete:
        (common.CONTENT / "editions" / f"{note_id}.json").unlink(missing_ok=True)
    for note_id in plan["remove"]:
        for stream in ("direct-english/published", "direct-english", "english-abstracts", "copyedits"):
            (common.CONTENT / stream / f"{note_id}.json").unlink(missing_ok=True)
    relations_path = common.CONTENT / "edition-relations.json"
    relations = common.read_json(relations_path)
    if obsolete and relations:
        relations["edges"] = [e for e in relations["edges"] if e["source"] not in obsolete and e["target"] not in obsolete]
        common.write_json(relations_path, relations)
    glossary_path = common.CONTENT / "edition-glossary.json"
    glossary = common.read_json(glossary_path)
    if obsolete and glossary:
        for key, term in list(glossary.items()):
            if (term.get("definition") or {}).get("source") in obsolete:
                del glossary[key]
            elif "changes" in term:
                term["changes"] = [v for v in term["changes"] if v.get("source") not in obsolete]
        common.write_json(glossary_path, glossary)
    changed = set(plan["new"]) | set(plan["updated"])
    for item in plan["public"]:
        entry = {"source_hash": item["source_hash"], "published": item["published"], "modified": item["modified"], "access_basis": item["access_basis"].split(":")[0]}
        if item["id"] in changed or not (common.ARTICLES / f"{item['id']}.json").exists() or articles.get(item["id"]) != entry:
            common.write_json(common.ARTICLES / f"{item['id']}.json", article_record(item))
        articles[item["id"]] = entry
    common.MEDIA.mkdir(parents=True, exist_ok=True)
    for name in plan["media_add"] + plan["media_update"]:
        shutil.copyfile(plan["export"]["assets"][name], common.MEDIA / name)
    for name in plan["media_remove"]:
        (common.MEDIA / name).unlink(missing_ok=True)
    s = plan["summary"]
    manifest.update({
        "schema": SCHEMA,
        "source": {"zip_sha256": s["zip_sha256"], "exported_at": s["exported_at"], "imported_at": stamp},
        "articles": dict(sorted(articles.items())),
    })
    common.write_json(common.CONTENT / "manifest.json", manifest)
    # Public audit trail: counts only, no titles or IDs of non-public items.
    log = common.read_json(common.CONTENT / "import-log.json", [])
    log.append({"imported_at": stamp, "zip_sha256": s["zip_sha256"], "exported_at": s["exported_at"],
                "items_in_xml": s["items_in_xml"], "public_in_export": s["public"], "published_total": len(articles),
                "quarantined": s["quarantined"], "not_public_in_export": s["not_public_in_export"],
                "new": s["new"], "updated": s["updated"], "unchanged": s["unchanged"], "removed": s["to_remove"],
                "missing_from_export_kept": s["missing_from_export"] if not plan["remove"] else len(set(plan["missing"]) - set(plan["remove"])),
                "access": access_breakdown(plan), "problems": s["problems"]})
    common.write_json(common.CONTENT / "import-log.json", log)


def rollback(private: pathlib.Path, name: str | None) -> str:
    snapshots = sorted(p for p in (private / "snapshots").glob("*") if (p / "meta.json").exists() and not p.name.endswith("-rolled-back"))
    if not snapshots:
        raise SystemExit("No snapshot to roll back to.")
    folder = private / "snapshots" / name if name else snapshots[-1]
    meta = common.read_json(folder / "meta.json")
    if meta is None:
        raise SystemExit(f"Snapshot not found: {folder}")
    if common.CONTENT.exists():
        shutil.rmtree(common.CONTENT)
    with tarfile.open(folder / "content.tar.gz") as tar:
        tar.extractall(common.CONTENT.parent, filter="data")
    common.CONTENT.mkdir(exist_ok=True)
    for added in meta["media_added"]:
        (common.MEDIA / added).unlink(missing_ok=True)
    for saved in meta["media_saved"]:
        shutil.copyfile(folder / "media" / saved, common.MEDIA / saved)
    folder.rename(folder.with_name(folder.name + "-rolled-back"))
    return meta["stamp"]


def rebuild() -> None:
    import build_site
    build_site.main([])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["preview", "apply", "rollback", "status", "review"])
    parser.add_argument("args", nargs="*")
    parser.add_argument("--zip", help="export ZIP to read (default: newest in the imports directory)")
    parser.add_argument("--imports-dir", help="directory holding export ZIPs (default: JINN_IMPORTS_DIR, D:\\JinnProject\\imports, or ./imports)")
    parser.add_argument("--dry-run", action="store_true", help="with apply: report only (same as preview)")
    parser.add_argument("--no-verify", action="store_true", help="do not ask note.com whether each article is free and public")
    parser.add_argument("--assume-public", action="store_true", help="publish status=publish articles even when access could not be verified")
    parser.add_argument("--on-unpublished", choices=["ask", "withdraw"], default="ask")
    parser.add_argument("--on-missing", choices=["keep", "remove"], default="keep")
    parser.add_argument("--snapshot", help="with rollback: snapshot name (default: latest)")
    parser.add_argument("--no-build", action="store_true")
    options = parser.parse_args(argv)

    with common.import_lock():
        return run(options, parser)


def run(options: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    imports = common.imports_dir(options.imports_dir)
    private = common.private_dir(imports)

    if options.command == "status":
        manifest = common.read_json(common.CONTENT / "manifest.json", {})
        print(json.dumps({"imports_dir": str(imports), "private_dir": str(private), "published": len(manifest.get("articles", {})), "source": manifest.get("source")}, ensure_ascii=False, indent=1))
        return 0
    if options.command == "review":
        if len(options.args) < 2 or options.args[0] not in ("approve", "hold", "clear"):
            parser.error("review approve|hold|clear <note_id>...")
        review = common.read_json(private / "review.json", {})
        for note_id in options.args[1:]:
            if options.args[0] == "clear":
                review.pop(note_id, None)
            else:
                review[note_id] = {"approve": "approved", "hold": "hold"}[options.args[0]]
        common.write_json(private / "review.json", dict(sorted(review.items())))
        print(f"{options.args[0]}: {len(options.args) - 1} article(s). Run preview/apply to take effect.")
        return 0
    if options.command == "rollback":
        stamp = rollback(private, options.snapshot)
        if not options.no_build:
            rebuild()
        print(f"Rolled back to the state before import {stamp}.")
        return 0

    stamp = now_stamp()
    while (private / "snapshots" / stamp).exists() or (private / "logs" / f"{stamp}-apply.json").exists():
        stamp += "x"
    export = load_export(find_zip(imports, options.zip), private)
    plan = build_plan(export, private, options.assume_public, not options.no_verify, options.on_unpublished, options.on_missing)
    mode = "preview" if options.command == "preview" or options.dry_run else "apply"
    if mode == "apply" and plan["blocking"]:
        mode = "blocked"
    report = write_private_records(plan, private, stamp, mode)
    print(report_text(plan, mode))
    print(f"Detailed log: {report}")
    if mode == "blocked":
        print("Nothing was changed.", file=sys.stderr)
        return 2
    if mode == "preview":
        print("Dry run: no public data was changed.")
        return 0
    apply(plan, private, stamp)
    if not options.no_build:
        rebuild()
    print(f"Applied. Snapshot {stamp} can be restored with: python archive/tools/note_import.py rollback")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
