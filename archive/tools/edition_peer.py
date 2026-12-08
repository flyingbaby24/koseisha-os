"""Independent, source-grounded comparison of disputed spans using a second local model."""

from collections import defaultdict

import common
import editions as ed
import edition_pipeline as flow
import edition_quality as qa
from edition_inference import keyed


def compare(nid, stop):
    r = ed.article(nid)
    p = common.read_json(ed.POLICY)
    ip, cp, rp = flow.files(nid)
    report = common.read_json(rp, {})
    if report.get("status") != "held":
        return report.get("status", "pending")
    structure = common.read_json(ip)
    state = common.read_json(cp)
    if (
        r["source_hash"] != report["source_hash"]
        or state["source_hash"] != r["source_hash"]
    ):
        raise ValueError("Review refers to a previous source revision")
    source = {x["id"]: x for x in structure["rows"]}
    model = p.get("peer_model")
    if not model or model == p.get("validation_model", p["model"]):
        return "held"
    # Deterministic constraints stay open. Grounded objections require two distinct
    # checks by the second model, one blind and one addressing the disputed evidence.
    disputed = defaultdict(list)
    for i in report["issues"]:
        if i.get("via") == "model":
            disputed[(i["lang"], i["id"])].append(i)
    decisions = state.setdefault("decisions", {})
    for lang in ("ja", "en"):
        rows = [x for x in structure["rows"] if (lang, x["id"]) in disputed]
        for group in flow.groups(rows, 8, 950):
            if stop():
                raise InterruptedError("中断しました")
            request = {
                x["id"]: dict(
                    source=x["text"], candidate=state["values"][x["id"]][lang]
                )
                for x in group
            }
            task = (
                "Compare each source with its candidate. Copy a short exact phrase from each, then give one demonstrable "
                "meaning change (lost or invented facts, polarity, speaker or term). If they say the same thing write an EMPTY STRING "
                "in changed_meaning. Wording differences alone are fine. Each pair uses the same fixed span in both languages. "
                "Use the article context for fragments; do not transfer content from a neighbouring line."
            )
            fields = ed.shape(
                dict(
                    source_quote=ed.TEXT,
                    candidate_quote=ed.TEXT,
                    changed_meaning=ed.TEXT,
                )
            )
            frame = dict(
                title=r["title"],
                context=flow.context(structure["rows"]),
                glossary=ed.glossary(r),
                pairs=request,
            )
            key = ed.digest([model, task, frame])
            cache = state.setdefault("peer_comparisons", {})
            if key not in cache:
                response = keyed(model, task, frame, "pairs", fields, output=1500)
                if set(response) != set(request):
                    raise ValueError("Incomplete independent comparison")
                cache[key] = response
                ed.atomic(cp, state)
            faithful = {}
            for sid, pair in request.items():
                d = cache[key][sid]
                if not (
                    d["source_quote"].strip()
                    and d["source_quote"] in pair["source"]
                    and d["candidate_quote"].strip()
                    and d["candidate_quote"] in pair["candidate"]
                    and not d["changed_meaning"].strip()
                ):
                    continue
                faithful[sid] = d
            disputed_evidence = [
                i
                for sid in faithful
                for i in disputed[(lang, sid)]
                if i.get("actionable", True)
            ]
            contested = (
                {
                    i["id"]
                    for i in qa.adjudicate(
                        r,
                        dict(p, validation_model=model),
                        structure,
                        state,
                        disputed_evidence,
                        stop,
                    )
                }
                if disputed_evidence
                else set()
            )
            for sid, d in faithful.items():
                for issue in disputed[(lang, sid)]:
                    if issue.get("actionable", True) and sid in contested:
                        continue
                    decision = qa.decision_id(issue, state)
                    decisions[decision] = dict(
                        id=sid,
                        by="independent_machine",
                        model=model,
                        source_quote=d["source_quote"],
                        target_quote=d["candidate_quote"],
                        comparison=key,
                    )
            ed.atomic(cp, state)
    remaining = qa.unresolved(report["issues"], state)
    report["peer_model"] = model
    report["peer_cleared"] = (
        report.get("peer_cleared", 0) + len(report["issues"]) - len(remaining)
    )
    if remaining or not disputed:
        report["issues"] = remaining
        ed.atomic(rp, report)
        return "held"
    # When disputed spans were the last obstacle, check transitions and the entire
    # argument independently before handing the candidate back to the publication gate.
    evidence = qa.global_review(
        r, dict(p, validation_model=model), structure, state, stop
    )
    if evidence:
        findings = []
        for i in evidence:
            sid = i["id"]
            if sid not in source:
                raise ValueError("Unknown independent evidence ID")
            findings.append(
                dict(
                    id=sid,
                    source_hash=r["source_hash"],
                    pair_hash=ed.digest(state["values"][sid]),
                    code="peer_context",
                    detail=i["detail"],
                    model=model,
                )
            )
        ed.atomic(flow.STATE / nid / "peer-findings.json", findings)
        report["issues"] = [dict(i, lang="en", via="peer") for i in findings]
        ed.atomic(rp, report)
        return "held"
    result = qa.finish(r, p, structure, state, "verify", stop)
    updated = common.read_json(rp)
    updated.update(peer_model=model, peer_cleared=report["peer_cleared"])
    ed.atomic(rp, updated)
    return result
