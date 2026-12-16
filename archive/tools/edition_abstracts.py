"""Independent, source-bound English titles and extractive abstracts."""

import re
import time

import common
import editions as ed
import edition_direct as direct
import edition_segments as seg
from edition_quality import english_checks

PRIVATE = ed.CACHE / "abstracts"
PUBLIC = common.CONTENT / "english-abstracts"
VERSION = "source-extracts-1"


def inputs(r, progress):
    entry = progress.get(r["id"], {})
    if entry.get("hash") != r["source_hash"] or not entry.get("summary"):
        raise ValueError("原文に対応する抽出要旨を生成してください")
    return {
        "title": r["title"],
        "passages": [s["text"] for s in entry["summary"]],
        "anchors": [s["id"] for s in entry["summary"]],
        "genre": entry["genre"],
    }


def signature(r, src):
    return ed.digest([VERSION, r["source_hash"], src, direct.models_for(r)[0], ed.glossary(r)])


def complete(src, candidate):
    return bool(
        isinstance(candidate, dict)
        and isinstance(candidate.get("title"), str)
        and candidate["title"].strip()
        and isinstance(candidate.get("passages"), list)
        and len(candidate["passages"]) == len(src["passages"])
        and all(isinstance(v, str) and v.strip() for v in candidate["passages"])
    )


def stage(state):
    if complete(state["source"], state.get("candidate")):
        return "candidate"
    return "partial" if state.get("candidate") else "pending"


def issues(r, src, candidate):
    if (
        not isinstance(candidate, dict)
        or not isinstance(candidate.get("passages"), list)
        or len(candidate["passages"]) != len(src["passages"])
    ):
        return ["missing"]
    issues = []
    terminology = common.read_json(common.CONTENT / "edition-glossary.json", {})
    for a, b in zip(
        [src["title"], *src["passages"]],
        [candidate.get("title"), *candidate["passages"]],
    ):
        if not isinstance(b, str) or not b.strip():
            issues.append("missing")
            continue
        if seg.JP.search(b) or re.search(r"⟦|⟧|<[^>]+>", b):
            issues.append("structure")
        issues.extend(
            x["code"]
            for x in english_checks(
                {"id": "excerpt", "text": a, "role": "text"}, {"en": b}
            )
        )
        for term in terminology.values():
            if term.get("kind") == "Jinn concept" and any(
                alias in a for alias in term.get("aliases", [])
            ):
                name = term["en"].split(" (")[0]
                if name.casefold() not in b.casefold():
                    issues.append("glossary: " + term["ja"] + " → " + name)
    return list(dict.fromkeys(issues))


def read(r, progress):
    src = inputs(r, progress)
    path = PRIVATE / (r["id"] + ".json")
    proof = signature(r, src)
    old = common.read_json(path, {})
    if old.get("signature") == proof:
        if old.get("candidate") and old.get("checks_version") != 2:
            old.update(flags=issues(r, src, old["candidate"]), checks_version=2)
            if old["status"] == "machine" and old["flags"]:
                old["status"] = "review"
        return old
    return dict(
        id=r["id"],
        hash=r["source_hash"],
        signature=proof,
        source=src,
        status="pending",
        model=direct.models_for(r)[0],
    )


def store_if_current(r, progress, candidate, expected):
    with common.import_lock(PRIVATE / (r["id"] + ".lock")):
        old = read(r, progress)
        if ed.digest(old) == expected:
            if old.get("candidate") and old["candidate"] != candidate.get("candidate"):
                ed.atomic(
                    PRIVATE.parent
                    / "abstract-repairs"
                    / (r["id"] + "-" + ed.digest(old["candidate"]) + ".json"),
                    old,
                )
            ed.atomic(PRIVATE / (r["id"] + ".json"), candidate)


def generate(records, progress, force=False):
    pending = {}
    for r in records:
        if direct.is_authored(r):
            continue
        state = read(r, progress)
        if force or not complete(state["source"], state.get("candidate")):
            pending[r["id"]] = (r, state)
    if not pending:
        return
    expected = {k: ed.digest(v) for k, (_, v) in pending.items()}
    request = {
        k: dict(
            title=v["source"]["title"],
            excerpts=dict(zip(v["source"]["anchors"], v["source"]["passages"])),
            genre=v["source"]["genre"],
            glossary=ed.glossary(r),
        )
        for k, (r, v) in pending.items()
    }
    start = time.monotonic()
    try:
        candidates = ed.infer(
            direct.MODEL,
            "Translate each original Japanese title and each ordered source excerpt into English. Return one translation under each original excerpt ID, even when two texts repeat. Each outer key is a different article. Keep passage count, quoted speech, names, quantities, polarity, subject, object, modality and literary register. Do not summarize, explain or add conclusions. Follow the supplied glossary in context.",
            request,
            ed.shape(
                {
                    k: ed.shape(
                        {
                            "title": ed.TEXT,
                            "excerpts": ed.shape(
                                {sid: ed.TEXT for sid in req["excerpts"]}
                            ),
                        }
                    )
                    for k, req in request.items()
                }
            ),
            context=12288,
            output=4200,
        )
    except (ValueError, OSError) as exc:
        if len(pending) > 1 and not isinstance(exc, OSError):
            rows = [r for r, _ in pending.values()]
            mid = len(rows) // 2
            generate(rows[:mid], progress, force)
            generate(rows[mid:], progress, force)
            return
        for k, (r, v) in pending.items():
            v.update(status="interrupted", error=str(exc))
            store_if_current(r, progress, v, expected[k])
        return
    cost = (time.monotonic() - start) / len(pending)
    for k, (r, v) in pending.items():
        result = candidates.get(k)
        parts = result.get("excerpts") if isinstance(result, dict) else None
        candidate = (
            dict(
                title=result.get("title", ""),
                passages=[parts.get(sid, "") for sid in v["source"]["anchors"]],
            )
            if isinstance(parts, dict)
            else None
        )
        flags = issues(r, v["source"], candidate)
        v.update(
            status="candidate" if complete(v["source"], candidate) else "incomplete",
            candidate=candidate,
            flags=flags,
            seconds=round(v.get("seconds", 0) + cost, 3),
            checks_version=2,
        )
        v.pop("review", None)
        store_if_current(r, progress, v, expected[k])


def validate(records, progress):
    items = {}
    for r in records:
        if direct.is_authored(r):
            continue
        d = read(r, progress)
        if (
            d["status"] not in {"quality", "owner"}
            and isinstance(d.get("candidate"), dict)
            and not d.get("review")
            and "missing" not in d.get("flags", [])
        ):
            items[r["id"]] = d
    if not items:
        return
    schema = ed.shape(
        dict(
            verdict={
                "type": "string",
                "enum": ["faithful", "wording", "uncertain", "defect"],
            },
            source_quote=ed.TEXT,
            target_quote=ed.TEXT,
            reason=ed.TEXT,
        )
    )
    frame = {
        k: dict(source=v["source"], translation=v["candidate"])
        for k, v in items.items()
    }
    out = ed.infer(
        direct.REVIEWER,
        "Compare every title and excerpt with its translation. Check speaker, object, proper names, numerical values, quotes, lyrics, omissions and negation. A wording preference is not an error. Never infer a missing claim from another article. Cite matching substrings in the pair. A possible defect is advice for review.",
        frame,
        ed.shape({k: schema for k in items}),
        context=12288,
        output=3000,
    )
    for k, v in items.items():
        q = out.get(k, {})
        source = [v["source"]["title"], *v["source"]["passages"]]
        target = [v["candidate"]["title"], *v["candidate"]["passages"]]
        grounded = all(
            isinstance(q.get(key), str)
            and q[key].strip()
            and any(q[key] in x for x in texts)
            for key, texts in (("source_quote", source), ("target_quote", target))
        )
        expected = ed.digest(v)
        v.update(
            status="machine"
            if grounded
            and not v["flags"]
            and q.get("verdict") in {"faithful", "wording"}
            else "review",
            review=dict(q, model=direct.REVIEWER, grounded=grounded),
        )
        store_if_current(ed.article(k), progress, v, expected)


def edit(r, progress, candidate, expected):
    with common.import_lock(PRIVATE / (r["id"] + ".lock")):
        state = read(ed.article(r["id"]), progress)
        if ed.digest(state) != expected:
            raise ValueError("候補が更新されています")
        flags = issues(r, state["source"], candidate)
        if "missing" in flags:
            raise ValueError("各抜粋と題名が必要です")
        state.update(candidate=candidate, status="candidate", flags=flags)
        state.pop("review", None)
        ed.atomic(PRIVATE / (r["id"] + ".json"), state)


def approve(r, progress, candidate, reviewer, note, expected, owner=False):
    with common.import_lock(PRIVATE / (r["id"] + ".lock")):
        return _approve(
            ed.article(r["id"]), progress, candidate, reviewer, note, expected, owner
        )


def _approve(r, progress, candidate, reviewer, note, expected, owner):
    state = read(r, progress)
    if ed.digest(state) != expected or not reviewer.strip() or not note.strip():
        raise ValueError("候補または原文が変更されています")
    flags = issues(r, state["source"], candidate)
    if "missing" in flags or "structure" in flags:
        raise ValueError("欠落または構造を修正してください")
    receipt = dict(
        id=r["id"],
        hash=r["source_hash"],
        signature=state["signature"],
        candidate=candidate,
        review="owner" if owner else "quality",
        reviewer=reviewer,
        note=note,
    )
    receipt["digest"] = ed.digest(receipt)
    ed.atomic(PUBLIC / (r["id"] + ".json"), receipt)
    state.update(
        candidate=candidate, status=receipt["review"], approved_digest=receipt["digest"]
    )
    ed.atomic(PRIVATE / (r["id"] + ".json"), state)


def published(r, progress, edition=None):
    independent = independent_publication(r, progress)
    if progress.get(r["id"], {}).get("hash") != r.get("source_hash"):
        return independent
    if edition is None:
        edition = direct.publication(r)
    if not edition or not edition.get("excerpts"):
        return independent
    if independent and independent["digest"] != edition.get("previous_abstract_receipt"):
        return independent
    by_id = {s["id"]: s["en"] for s in edition["direct"]["segments"]}
    return dict(review=edition["review"], candidate=dict(
        title=edition["en"][0], passages=[by_id[sid] for sid in inputs(r, progress)["anchors"]]
    ))


def independent_publication(r, progress):
    d = common.read_json(PUBLIC / (r["id"] + ".json"))
    if not d:
        return None
    try:
        src = inputs(r, progress)
        if (
            d["id"] == r["id"]
            and d["signature"] == signature(r, src)
            and d["hash"] == r["source_hash"]
            and d["review"] in {"quality", "owner"}
            and d["note"]
            and d["reviewer"]
            and d["digest"] == ed.digest({k: v for k, v in d.items() if k != "digest"})
            and not {"missing", "structure"}.intersection(
                issues(r, src, d["candidate"])
            )
        ):
            return d
    except (KeyError, TypeError, ValueError):
        pass
    return None
