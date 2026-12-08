"""Independently check every span of a release candidate, including apparent passes."""

import os

import common
import editions as ed
import edition_pipeline as flow
import edition_quality as qa
import edition_segments as seg
from edition_inference import keyed

VERSION = "independent-full-text-1"


def publishable(r, d):
    if not qa.eligible(r, d):
        return False
    proof = d["quality_gate"].get("independent", {})
    spans = d.get("segments")
    return (
        isinstance(proof, dict)
        and isinstance(spans, list)
        and bool(spans)
        and proof.get("version") == VERSION
        and proof.get("digest") == qa.seal(d)
        and proof.get("segments") == len(spans)
        and bool(proof.get("model"))
        and proof.get("model") != d.get("model")
    )


def certify(nid, stop, repair=True):
    r = ed.article(nid)
    p = common.read_json(ed.POLICY)
    ip, cp, rp = flow.files(nid)
    report = common.read_json(rp, {})
    pub = ed.EDITIONS / (nid + ".json")
    d = common.read_json(pub)
    if report.get("status") != "passed":
        return report.get("status", "pending")
    if not qa.eligible(r, d):
        raise ValueError("Primary pass has no matching release candidate")
    model = p.get("peer_model")
    if not model or model in {p["model"], p.get("validation_model", p["model"])}:
        raise ValueError("Independent release reviewer required")
    if publishable(r, d) and d["quality_gate"]["independent"]["model"] == model:
        return "passed"
    struct = common.read_json(ip)
    state = common.read_json(cp)
    rows = struct["rows"]
    if (
        seg.assemble(struct, state["values"], "en") != d["en"]
        or seg.assemble(struct, state["values"], "ja") != d["ja"]
    ):
        raise ValueError("Candidate/checkpoint mismatch")
    issues = []
    missing = []
    for left, right, phrase in seg.duplicated_inline(
        rows, state["values"], struct["genre"]
    ):
        issues.extend(qa.item("inline_duplicate", sid, phrase) for sid in (left, right))
    for language, slot, reason in ed.checks(r, d):
        sid = next(x["id"] for x in rows if x["slot"] == slot)
        issues.append(qa.item("source_fact", sid, reason, language))
    task = (
        "Compare EACH aligned source and English candidate. Copy a short exact phrase from each, then give one "
        "specific changed meaning, or the empty string if faithful. Wording choices alone are fine. "
        "Read fragments using their context. Check who acts on whom, especially causatives and passives; "
        "being made to choose and being chosen are different. Do not invent physical actions, diagnoses, "
        "intentions or evidence. Preserve names, amounts, qualifications, line breaks and attribution."
    )
    schema = ed.shape(
        dict(source_quote=ed.TEXT, candidate_quote=ed.TEXT, changed_meaning=ed.TEXT)
    )
    cache = state.setdefault("release_comparisons", {})
    for group in flow.groups(rows, 10, 850):
        if stop():
            raise InterruptedError("中断しました")
        targets = {
            x["id"]: dict(source=x["text"], candidate=state["values"][x["id"]]["en"])
            for x in group
            if seg.JP.search(x["text"]) or x["text"] != state["values"][x["id"]]["en"]
        }
        if not targets:
            continue
        request = dict(
            title=r["title"],
            genre=struct["genre"],
            context=flow.context(rows),
            terms=ed.glossary(r),
            pairs=targets,
        )
        key = ed.digest([VERSION, model, task, request])
        if key not in cache:
            cache[key] = keyed(model, task, request, "pairs", schema, output=1700)
            ed.atomic(cp, state)
        for sid, pair in targets.items():
            ev = cache[key][sid]
            grounded = bool(
                ev["source_quote"].strip()
                and ev["source_quote"] in pair["source"]
                and ev["candidate_quote"].strip()
                and ev["candidate_quote"] in pair["candidate"]
            )
            if not grounded:
                missing.append(
                    dict(
                        qa.item(
                            "independent_evidence",
                            sid,
                            "Exact source/target evidence missing",
                        ),
                        actionable=False,
                    )
                )
            elif ev["changed_meaning"].strip():
                issues.append(
                    dict(
                        qa.item("independent_semantics", sid, ev["changed_meaning"]),
                        via="model",
                        actionable=True,
                        source_quote=ev["source_quote"],
                        target_quote=ev["candidate_quote"],
                    )
                )
    # Verify proposed defects against the actual strings before acting on them.
    narrative = qa.global_review(
        r, dict(p, validation_model=model), struct, state, stop
    )
    proposals = issues + narrative
    supported = qa.adjudicate(r, p, struct, state, proposals, stop)
    flagged = {(i["id"], i["lang"]) for i in supported}
    disputed = [i for i in proposals if (i["id"], i["lang"]) not in flagged]
    supported += (
        qa.adjudicate(r, dict(p, validation_model=model), struct, state, disputed, stop)
        + missing
    )
    supported = qa.unresolved(supported, state)
    if supported:
        new = []
        for i in supported:
            new.append(
                dict(
                    id=i["id"],
                    lang=i["lang"],
                    source_hash=r["source_hash"],
                    pair_hash=ed.digest(state["values"][i["id"]]),
                    code=i["code"],
                    detail=i["detail"],
                    model=model,
                    actionable=i.get("actionable", True),
                )
            )
        active = flow.STATE / nid / "peer-findings.json"
        old = common.read_json(active, [])
        ed.atomic(active, list({ed.digest(i): i for i in old + new}.values()))
        os.replace(pub, flow.STATE / nid / "withdrawn-edition.json")
        report.update(status="held", issues=supported, independent_model=model)
        ed.atomic(rp, report)
        if repair and any(
            i.get("actionable", True)
            and i["id"] not in state.get("manual", {})
            and i["id"] not in state.get("repair_history", {})
            for i in supported
        ):
            if qa.finish(r, p, struct, state, "verify", stop) == "passed":
                return certify(nid, stop, False)
        return "held"
    d["quality_gate"]["independent"] = dict(
        version=VERSION, model=model, segments=len(rows), digest=qa.seal(d)
    )
    ed.atomic(pub, d)
    report.update(independent_model=model, independent_segments=len(rows))
    ed.atomic(rp, report)
    return "passed"
