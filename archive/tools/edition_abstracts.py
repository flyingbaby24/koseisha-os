"""Independent, source-bound English titles and extractive abstracts."""

import re
import time

import common
import editions as ed
import edition_direct as direct
import edition_segments as seg

PRIVATE = ed.CACHE / "abstracts"
PUBLIC = common.CONTENT / "english-abstracts"
VERSION = "source-extracts-1"
TEXT_LIST = {"type": "array", "items": ed.TEXT}
FIELDS = ed.shape({"title": ed.TEXT, "passages": TEXT_LIST})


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
    return ed.digest([VERSION, r["source_hash"], src, direct.MODEL, ed.glossary(r)])


def issues(r, src, candidate):
    if (
        not isinstance(candidate, dict)
        or not isinstance(candidate.get("passages"), list)
        or len(candidate["passages"]) != len(src["passages"])
    ):
        return ["missing"]
    issues = []
    for a, b in zip(
        [src["title"], *src["passages"]],
        [candidate.get("title"), *candidate["passages"]],
    ):
        if not isinstance(b, str) or not b.strip():
            issues.append("missing")
            continue
        if seg.JP.search(b) or re.search(r"⟦|⟧|<[^>]+>", b):
            issues.append("structure")
        if not seg.same_quantities(a, b):
            issues.append("quantity_check")
        for name, forms in common.read_json(
            common.META / "edition-names.json", {}
        ).items():
            if name in a and not any(v.casefold() in b.casefold() for v in forms):
                issues.append("name_check")
    return list(dict.fromkeys(issues))


def read(r, progress):
    src = inputs(r, progress)
    path = PRIVATE / (r["id"] + ".json")
    proof = signature(r, src)
    old = common.read_json(path, {})
    if old.get("signature") == proof:
        return old
    return dict(
        id=r["id"],
        hash=r["source_hash"],
        signature=proof,
        source=src,
        status="pending",
        model=direct.MODEL,
    )


def generate(records, progress, force=False):
    pending = {}
    for r in records:
        state = read(r, progress)
        if force or state.get("candidate") is None:
            pending[r["id"]] = (r, state)
    if not pending:
        return
    request = {
        k: dict(
            title=v["source"]["title"],
            excerpts=v["source"]["passages"],
            genre=v["source"]["genre"],
            glossary=ed.glossary(r),
        )
        for k, (r, v) in pending.items()
    }
    start = time.monotonic()
    try:
        candidates = ed.infer(
            direct.MODEL,
            "Translate each original Japanese title and each ordered source excerpt into English. Each key is a different article. Keep passage count, quoted speech, names, quantities, polarity, subject, object, modality and literary register. Do not summarize, explain or add conclusions. Follow the supplied glossary in context.",
            request,
            ed.shape({k: FIELDS for k in request}),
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
        for k, (_, v) in pending.items():
            v.update(status="interrupted", error=str(exc))
            ed.atomic(PRIVATE / (k + ".json"), v)
        return
    cost = (time.monotonic() - start) / len(pending)
    for k, (r, v) in pending.items():
        candidate = candidates.get(k)
        flags = issues(r, v["source"], candidate)
        v.update(
            status="candidate" if candidate else "incomplete",
            candidate=candidate,
            flags=flags,
            seconds=round(cost, 3),
        )
        v.pop("review", None)
        ed.atomic(PRIVATE / (k + ".json"), v)


def validate(records, progress):
    items = {}
    for r in records:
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
        with common.import_lock(PRIVATE / (k + ".lock")):
            if ed.digest(common.read_json(PRIVATE / (k + ".json"), {})) != ed.digest(v):
                continue
            v.update(
                status="machine"
                if grounded
                and not v["flags"]
                and q.get("verdict") in {"faithful", "wording"}
                else "review",
                review=dict(q, model=direct.REVIEWER, grounded=grounded),
            )
            ed.atomic(PRIVATE / (k + ".json"), v)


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


def published(r, progress):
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
