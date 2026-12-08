"""Decide whether this exact 50-article evaluation can be extended."""

import common
import editions as ed
import edition_certify as cert
import edition_pipeline as flow
import edition_quality as qa

REQUIRED = 45


def candidate(nid):
    r = ed.article(nid)
    rep = common.read_json(flow.files(nid)[2], {})
    if rep.get("source_hash") == r["source_hash"]:
        if rep.get("status") == "held":
            return r["source_hash"], "held", None, False
        if rep.get("status") == "passed":
            doc = common.read_json(ed.EDITIONS / (nid + ".json"))
            if cert.publishable(r, doc) and not ed.checks(r, doc):
                return (
                    r["source_hash"],
                    "passed",
                    qa.seal(doc),
                    doc["review"] in {"quality", "owner"},
                )
    return r["source_hash"], "pending", None, False


def evaluate():
    ids = common.read_json(flow.COHORT)
    if len(ids) != 50 or len(set(ids)) != 50:
        raise ValueError("Invalid validation cohort")
    rows = []
    passed = []
    reviewed = []
    errors = {}
    for nid in ids:
        try:
            source, status, digest, editorial = candidate(nid)
        except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
            errors[nid] = str(exc)
            rows.append([nid, None, "error", None])
            continue
        if status == "passed":
            passed.append(nid)
        if editorial:
            reviewed.append(nid)
        rows.append([nid, source, status, digest])
    return dict(
        fingerprint=ed.digest(rows),
        completed=sum(row[2] in {"passed", "held"} for row in rows),
        errors=errors,
        passed=len(passed),
        reviewed=reviewed,
        required=REQUIRED,
    )


def record_sample(gate, ids, major, reason):
    if (
        not reason.strip()
        or not ids
        or not set(ids) <= set(common.read_json(flow.COHORT))
    ):
        raise ValueError("評価した記事と対照結果を記入してください")
    if not major and not set(ids) <= set(gate["reviewed"]):
        raise ValueError("確認済みの合格サンプルを指定してください")
    note = dict(
        fingerprint=gate["fingerprint"],
        sample=list(ids),
        major=bool(major),
        reason=reason,
    )
    ed.atomic(flow.STATE / "cohort-sample.json", note)


def qualifies(gate, review):
    return (
        gate["completed"] == 50
        and gate["passed"] >= gate["required"]
        and review.get("fingerprint") == gate["fingerprint"]
        and review.get("major") is False
        and bool(review.get("sample"))
        and set(review["sample"]) <= set(gate["reviewed"])
    )


def continue_batch(stop, log=print):
    gate = evaluate()
    checked = common.read_json(flow.STATE / "cohort-sample.json", {})
    eligible = qualifies(gate, checked)
    ed.atomic(
        flow.STATE / "cohort-gate.json", dict(gate, eligible=eligible, sample=checked)
    )
    log(
        f"追加50件の最終判定 {gate['completed']}/50、合格 {gate['passed']}/50、展開基準 {gate['required']}/50。"
    )
    if not eligible:
        log(
            "残りの記事は開始していません。確認待ちと現在の標本評価を参照してください。"
        )
        return {}
    excluded = set(common.read_json(flow.COHORT)) | set(
        common.read_json(ed.POLICY)["pilot"]
    )
    pending = []
    for nid, row in ed.manifest().items():
        if nid in excluded:
            continue
        report = common.read_json(flow.files(nid)[2], {})
        if report.get("source_hash") == row["source_hash"]:
            if report.get("status") == "held":
                continue
            if report.get("status") == "passed" and cert.publishable(
                ed.article(nid), common.read_json(ed.EDITIONS / (nid + ".json"))
            ):
                continue
        pending.append(nid)
    return flow.run(pending, stop=stop, log=log)
