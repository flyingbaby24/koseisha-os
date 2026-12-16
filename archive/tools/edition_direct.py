"""Direct original-to-English generation and evidence-bound segment review."""

import argparse
import re
from collections import Counter

import common
import editions as ed
import edition_source as src
import edition_segments as seg

PRIVATE = ed.CACHE / "direct"
RELEASE = common.CONTENT / "direct-english"
RECIPE = "original-semantic-blocks-v1"
MODEL = "qwen3.6:35b-a3b"
REVIEWER = "gemma4:12b-it-qat"
GOOD = {"semantic", "owner"}
VERDICTS = ["faithful", "minor", "major", "uncertain"]
REVIEW_SCHEMA = ed.shape(
    dict(
        verdict={"type": "string", "enum": VERDICTS},
        source_quote=ed.TEXT,
        target_quote=ed.TEXT,
        reason=ed.TEXT,
    )
)


def visible(markup):
    return "".join(v for k, v, _ in src.SourceHTML(markup).tokens if k == "text")


def is_authored(r):
    return bool(re.fullmatch(r"j[0-9a-f]{32}", r["id"]))


def models_for(r):
    if is_authored(r):
        return "gpt-6.3-astra", "gpt-6.2-astra"
    return MODEL, REVIEWER


def prepare(r):
    kind = seg.genre(r, common.read_json(ed.POLICY))
    terms = ed.glossary(r)
    # Atlas topic labels are contextual hints. A common noun such as 問い is not
    # obliged to take the capitalized plural form used in a navigation label.
    names = common.read_json(common.META / "edition-names.json", {})
    fixed = {name: forms[0] for name, forms in names.items() if name in terms and forms}
    rows, stream = src.units(r, kind, fixed)
    recipe = ed.digest([RECIPE, *models_for(r), kind, terms, fixed])
    return kind, rows, stream, recipe


def accept_shape(row, en):
    markup = src.restore(row, en)
    text = visible(markup)
    if (
        not text.strip()
        or seg.JP.search(text)
        or re.search(r"(?<!\w)s[0-9a-f]{14}(?!\w)", text)
    ):
        raise ValueError("Empty, untranslated text or internal segment ID")
    if Counter(re.findall(r"\d+", row["source"])) != Counter(re.findall(r"\d+", text)):
        raise ValueError("Numeric inventory changed")
    return text


def groups(rows, limit=6, chars=1300):
    group = []
    size = 0
    for row in rows:
        if group and (len(group) >= limit or size + len(row["source"]) > chars):
            yield group
            group = []
            size = 0
        group.append(row)
        size += len(row["source"])
    if group:
        yield group


def evidence_ok(verdict, source, target):
    return (
        verdict.get("verdict") in VERDICTS
        and bool(verdict.get("source_quote"))
        and verdict["source_quote"] in source
        and bool(verdict.get("target_quote"))
        and verdict["target_quote"] in target
    )


def status(path):
    data = common.read_json(path, {})
    return Counter(v["state"] for v in data.get("units", {}).values())


def release(r, rows, stream, state):
    if (
        state.get("source_hash") != r["source_hash"]
        or state.get("whole", {}).get("verdict") != "faithful"
        or not state["whole"].get("windows")
    ):
        return None
    if set(state["units"]) != {x["id"] for x in rows}:
        return None
    candidates = {}
    for row in rows:
        unit = state["units"][row["id"]]
        text = accept_shape(row, unit["en"])
        if (
            unit.get("state") not in GOOD
            or unit.get("review", {}).get("verdict") not in {"faithful", "minor"}
            or not evidence_ok(unit["review"], row["source"], text)
        ):
            return None
        candidates[row["id"]] = src.restore(row, unit["en"])
    title = visible(candidates[rows[0]["id"]])
    body = "".join(v if k == "html" else candidates[v] for k, v in stream[1:])
    review = (
        "owner"
        if all(x["state"] == "owner" for x in state["units"].values())
        else ("quality" if state.get("editorial") else "machine")
    )
    return dict(
        title=title,
        markup=body,
        segments=[
            dict(id=x["id"], source=x["source"], en=visible(candidates[x["id"]]))
            for x in rows
        ],
        state=review,
    )


def qualified():
    scores = common.read_json(common.META / "direct-validation.json", {})
    # This calibrated route can be updated after a new labelled comparison.
    # Treat abstentions on known defects as missed. Use a separately sampled corpus.
    return (
        scores.get("recipe") == RECIPE
        and scores.get("translator") == MODEL
        and scores.get("reviewer") == REVIEWER
        and scores.get("independent_holdout") is True
        and scores.get("defects", 0) >= 10
        and scores.get("controls", 0) >= 10
        and scores["detected"] / scores["defects"] >= 0.9
        and scores["false_major"] / scores["controls"] <= 0.1
    )


def reviewed(data):
    proof = data.get("editorial", {})
    return bool(
        proof.get("reviewer")
        and proof.get("conclusion")
        and proof.get("unit_digest") == ed.digest(data["units"])
    )


def save_release(nid, state):
    public = dict(state)
    public["units"] = {
        sid: {k: u[k] for k in ("en", "state", "review")}
        for sid, u in state["units"].items()
    }
    if reviewed(state):
        public["editorial"] = dict(
            state["editorial"], unit_digest=ed.digest(public["units"])
        )
    public["digest"] = ed.digest(public)
    ed.atomic(RELEASE / (nid + ".json"), public)


def editorial(nid, reviewer, decisions, conclusion):
    """Import an independent source comparison bound to each exact proposed translation."""
    r = ed.article(nid)
    kind, rows, stream, recipe = prepare(r)
    path = PRIVATE / (nid + ".json")
    state = common.read_json(path)
    if (
        state["recipe"] != recipe
        or state["source_hash"] != r["source_hash"]
        or not reviewer
        or not conclusion.strip()
    ):
        raise ValueError("Editorial source mismatch")
    if set(decisions) != {x["id"] for x in rows}:
        raise ValueError("Incomplete article comparison")
    for row in rows:
        u = state["units"][row["id"]]
        d = decisions[row["id"]]
        if (
            d["source"] != row["source"]
            or u.get("en") != d["previous"]
            or not d["reason"].strip()
        ):
            raise ValueError("Editorial evidence mismatch")
        text = accept_shape(row, d["en"])
        if d["en"] != d["previous"]:
            u.setdefault("history", []).append("fixed")
        if u.get("review"):
            u["model_review"] = u["review"]
        u.update(
            en=d["en"],
            state="semantic",
            issue="",
            review=dict(
                verdict="faithful",
                source_quote=row["source"],
                target_quote=text,
                reason=d["reason"],
                reviewer=reviewer,
            ),
        )
    state["whole"] = dict(
        verdict="faithful", windows=[dict(verdict="faithful", reason=conclusion)]
    )
    state["editorial"] = dict(
        reviewer=reviewer, conclusion=conclusion, unit_digest=ed.digest(state["units"])
    )
    if not release(r, rows, stream, state):
        raise ValueError("Editorial release failed")
    ed.atomic(path, state)
    save_release(nid, state)


def published(r):
    data = common.read_json(RELEASE / (r["id"] + ".json"))
    if not data or data.get("source_hash") != r["source_hash"]:
        return None
    _, rows, stream, recipe = prepare(r)
    if (
        data.get("recipe") != recipe
        or (data.get("model"), data.get("reviewer")) != models_for(r)
        or data.get("digest")
        != ed.digest({k: v for k, v in data.items() if k != "digest"})
    ):
        return None
    if not (
        reviewed(data)
        or (not is_authored(r) and qualified())
        or all(u.get("state") == "owner" for u in data["units"].values())
    ):
        return None
    return release(r, rows, stream, data)


def display_markup(row, value, text):
    if not row["inline"]:
        return src.E(text, quote=False)
    # Fully emphasized Japanese 万 quantities retain their complete original markup.
    match = re.fullmatch(r"<strong>([^<>]+)</strong>", value)
    if match and "万" in row["source"]:
        converted = re.sub(
            r"\b([0-9]+) × ten thousand\b",
            lambda m: f"{int(m[1]) * 10000:,}",
            match[1],
        )
        if converted != match[1] and converted == src.E(text, quote=False):
            return "<strong>" + converted + "</strong>"
    raise ValueError("A display override cannot replace inline markup")


def publication(r, prior=None):
    """Read an approved publication independently of the private editing queue."""
    data = common.read_json(RELEASE / "published" / (r["id"] + ".json"), {})
    if not data or data.get("source_hash") != r["source_hash"]:
        return None
    if prior and "direct" in prior:
        receipt = common.read_json(RELEASE / (r["id"] + ".json"), {})
        if receipt.get("digest") != data.get("previous_receipt"):
            return None
    if data["digest"] != ed.digest({k: v for k, v in data.items() if k != "digest"}):
        raise ValueError("English publication digest mismatch: " + r["id"])
    if data["id"] != r["id"]:
        raise ValueError("English publication article mismatch")
    # A future import may extend the glossary or change the model used for
    # candidates. Reconstruct this approved version with its original locks.
    rows, stream = src.units(r, data["genre"], data["fixed_terms"])
    targets = data["units"]
    if targets.keys() != {row["id"] for row in rows}:
        raise ValueError("English publication segment mismatch: " + r["id"])
    segments, markup, texts = [], {}, {}
    for row in rows:
        sid = row["id"]
        value = src.restore(row, targets[sid])
        if sid in data["display"]:
            value = display_markup(row, value, data["display"][sid])
        markup[sid] = value
        texts[sid] = visible(value)
        part = dict(id=sid, source=row["source"], en=texts[sid])
        if sid in data["aliases"]:
            part["aliases"] = data["aliases"][sid]
        segments.append(part)
    excerpts = [texts[sid] for sid in data["extract_ids"]]
    title = segments[0]["en"]
    body = "".join(value if kind == "html" else markup[value] for kind, value in stream[1:])
    result = dict(
        direct=dict(title=title, markup=body, segments=segments, notes=data["notes"], state="machine"),
        en=list(texts.values()), excerpts=excerpts, review="machine",
        metadata=dict(summary_en=" ".join(excerpts)),
        previous_abstract_receipt=data.get("previous_abstract_receipt"),
    )
    if prior and "direct" not in prior:
        result["prior_edition"] = prior
    return result


def article_lock(nid):
    return common.import_lock(PRIVATE / (nid + ".lock"))


def run(nid, stop=lambda: False, retry=False, *, candidate_only=True):
    with article_lock(nid):
        return _run(nid, stop, retry, candidate_only)


def _run(nid, stop, retry, candidate_only):
    r = ed.article(nid)
    if is_authored(r):
        raise ValueError("直接登録の翻訳は登録画面の処理再開でこの版の送信を確認してください")
    kind, rows, stream, recipe = prepare(r)
    path = PRIVATE / (nid + ".json")
    state = common.read_json(path, {})
    if state.get("recipe") != recipe or state.get("source_hash") != r["source_hash"]:
        state = dict(
            source_hash=r["source_hash"],
            recipe=recipe,
            model=MODEL,
            reviewer=REVIEWER,
            units={x["id"]: dict(state="pending") for x in rows},
        )
    units = state["units"]

    def save():
        ed.atomic(path, state)

    def halted():
        if stop():
            raise InterruptedError("中断しました")

    def context(group):
        ids = {x["id"] for x in group}
        indices = {
            j
            for i, x in enumerate(rows)
            if x["id"] in ids
            for j in (i - 1, i + 1)
            if 0 <= j < len(rows)
        }
        return dict(
            title=r["title"],
            genre=kind,
            policy=seg.GENRES[kind],
            outline=[h["text"] for h in r.get("headings", [])][:25],
            neighbours=[rows[j]["source"][:500] for j in sorted(indices)],
            glossary=ed.glossary(r),
        )

    for group in groups(
        [
            x
            for x in rows
            if units[x["id"]]["state"] == "pending"
            or (
                (retry is True or (isinstance(retry, set) and x["id"] in retry))
                and units[x["id"]]["state"] == "review"
            )
        ]
    ):
        halted()
        req = {
            x["id"]: dict(
                original=x["source"],
                template=x["protected"],
                markers=[
                    v["value"] if not v["html"] else "original inline boundary"
                    for v in x["locks"]
                ],
                repair=units[x["id"]].get("issue", ""),
            )
            for x in group
        }
        error = "missing response"
        try:
            out = ed.infer(
                MODEL,
                "Translate the original Japanese directly into English. Return just the English text for each key. Use the template placeholders exactly once for the corresponding original words or inline boundaries, in natural English order. Do not repeat their expansions or invent nouns. Neighbours are context only. Preserve force and quoted speech.",
                dict(**context(group), passages=req),
                ed.shape({k: ed.TEXT for k in req}),
                context=8192,
                output=2500,
            )
        except (ValueError, OSError, KeyError) as ex:
            out = {}
            error = str(ex)
        for x in group:
            sid = x["id"]
            u = units[sid]
            previous = u.get("en")
            if sid not in out:
                u.update(state="review", issue=error)
                continue
            u.pop("disposition", None)
            u.pop("review", None)
            aligned = src.align(x, out[sid])
            u.update(en=aligned, state="fixed" if previous else "translated")
            u.setdefault("history", []).append(u["state"])
            try:
                accept_shape(x, aligned)
                u.update(state="structure", issue="")
            except ValueError as ex:
                u.update(state="review", issue=str(ex))
            u["history"].append(u["state"])
        state.pop("whole", None)
        save()
    for group in groups([x for x in rows if units[x["id"]]["state"] == "structure"]):
        halted()
        frame = {
            x["id"]: dict(
                source=x["source"],
                translation=accept_shape(x, units[x["id"]]["en"]),
                source_inline=x["inline"],
                target_inline=src.inline_evidence(
                    src.SourceHTML(src.restore(x, units[x["id"]]["en"])).tokens
                ),
            )
            for x in group
        }
        try:
            out = ed.infer(
                REVIEWER,
                "Compare each complete semantic unit with its original. Check the words actually emphasized or linked in source_inline and target_inline. Treat word choice and grammatical reordering as minor or faithful. A changed claim, attribution, negation, omitted condition or repeated line is major. Mark unresolved ambiguity uncertain. Quote exact substrings of the designated source and target.",
                dict(**context(group), pairs=frame),
                ed.shape({k: REVIEW_SCHEMA for k in frame}),
                context=8192,
                output=2300,
            )
        except (ValueError, OSError, KeyError):
            out = {}
        for sid, pair in frame.items():
            verdict = out.get(sid, {})
            good = evidence_ok(
                verdict, pair["source"], pair["translation"]
            ) and verdict["verdict"] in {"faithful", "minor"}
            units[sid].update(
                state="semantic" if good else "review",
                review=verdict,
                issue=""
                if good
                else verdict.get("reason", "Missing grounded comparison"),
            )
            units[sid].setdefault("history", []).append(units[sid]["state"])
        save()
    if all(u["state"] in GOOD for u in units.values()) and "whole" not in state:
        # Contiguous bounded windows preserve coverage for large articles, with a shared passage at seams.
        decisions = []
        previous = []
        for group in groups(rows, limit=10, chars=1600):
            halted()
            frame = [
                dict(source=x["source"], en=accept_shape(x, units[x["id"]]["en"]))
                for x in previous + group
            ]
            previous = group[-1:]
            v = ed.infer(
                REVIEWER,
                "Check the ordered article passages together for drift between lines, speaker changes, duplicated or borrowed meaning, lost qualifications and argument continuity. Minor surface variation is faithful. If uncertain, give uncertain. Give a reason.",
                dict(title=r["title"], genre=kind, passages=frame),
                ed.shape(
                    dict(
                        verdict={
                            "type": "string",
                            "enum": ["faithful", "major", "uncertain"],
                        },
                        reason=ed.TEXT,
                    )
                ),
                context=8192,
                output=500,
            )
            decisions.append(v)
        if len(decisions) > 1 and all(d["verdict"] == "faithful" for d in decisions):
            outline = [
                dict(
                    first=g[0]["source"],
                    last=g[-1]["source"],
                    first_en=accept_shape(g[0], units[g[0]["id"]]["en"]),
                    last_en=accept_shape(g[-1], units[g[-1]["id"]]["en"]),
                    review=d["reason"],
                )
                for g, d in zip(groups(rows, limit=10, chars=1600), decisions)
            ]
            # If the cross-window account cannot fit, leave it for independent review.
            if sum(len(str(x)) for x in outline) > 8500:
                decisions.append(
                    dict(
                        verdict="uncertain",
                        reason="Article-level review requires a longer context",
                    )
                )
            else:
                decisions.append(
                    ed.infer(
                        REVIEWER,
                        "Compare the movement of the argument across the ordered windows, including opening, changes of stance and conclusion. Mark uncertain when the evidence is insufficient.",
                        dict(title=r["title"], windows=outline),
                        ed.shape(
                            dict(
                                verdict={
                                    "type": "string",
                                    "enum": ["faithful", "major", "uncertain"],
                                },
                                reason=ed.TEXT,
                            )
                        ),
                        context=8192,
                        output=500,
                    )
                )
        state["whole"] = dict(
            verdict="faithful"
            if all(d["verdict"] == "faithful" for d in decisions)
            else "uncertain",
            windows=decisions,
        )
        save()
    if release(r, rows, stream, state):
        if (
            reviewed(state)
            or qualified()
            or all(u["state"] == "owner" for u in units.values())
        ):
            if not candidate_only:
                save_release(nid, state)
        return "semantic"
    return "review"


DISPOSITIONS = {
    "mistranslation": "確認済み誤訳",
    "structure": "構造破損",
    "omission": "翻訳漏れ",
    "acceptable": "許容表現差",
    "false_positive": "検証の誤検出",
    "uncertain": "判断不能",
}


def triage(unit):
    if unit.get("disposition") in DISPOSITIONS:
        return unit["disposition"]
    if not unit.get("en"):
        return "omission" if unit["state"] == "review" else "pending"
    if unit["state"] == "review":
        return "uncertain" if "review" in unit else "structure"
    return (
        "acceptable"
        if unit.get("review", {}).get("verdict") == "minor"
        else unit["state"]
    )


def classify(nid, sid, expected, category, reason):
    if category not in DISPOSITIONS or not reason.strip():
        raise ValueError("区分と原文対照の根拠を入力してください")
    with article_lock(nid):
        r = ed.article(nid)
        _, rows, _, recipe = prepare(r)
        path = PRIVATE / (nid + ".json")
        state = common.read_json(path)
        u = state["units"][sid]
        if (
            state["recipe"] != recipe
            or state["source_hash"] != r["source_hash"]
            or ed.digest(u) != expected
        ):
            raise ValueError("原文または候補が更新されています")
        if category in {"acceptable", "false_positive"}:
            return _correct(nid, sid, u["en"], expected, True, category, reason)
        u.update(state="review", disposition=category, issue=reason)
        state.pop("whole", None)
        ed.atomic(path, state)


def approve_article(nid, expected, note):
    with article_lock(nid):
        r = ed.article(nid)
        _, rows, stream, recipe = prepare(r)
        path = PRIVATE / (nid + ".json")
        state = common.read_json(path, {})
        if (
            not note.strip()
            or ed.digest(state) != expected
            or state.get("recipe") != recipe
        ):
            raise ValueError("原文と現在の候補を開き直してください")
        if not all(u.get("state") in GOOD for u in state["units"].values()):
            raise ValueError("未解決区間を先に原文と照合してください")
        state["whole"] = dict(
            verdict="faithful",
            windows=[dict(verdict="faithful", reason=note, reviewer="Owner")],
        )
        state["editorial"] = dict(
            reviewer="Owner", conclusion=note, unit_digest=ed.digest(state["units"])
        )
        if not release(r, rows, stream, state):
            raise ValueError("区間証跡と原文の検証に失敗しました")
        ed.atomic(path, state)
        save_release(nid, state)


def batch(ids, stop=lambda: False, retry=False):
    results = {}
    for nid in ids:
        if stop():
            break
        try:
            results[nid] = run(nid, stop, retry)
        except InterruptedError:
            break
        except (ValueError, KeyError, OSError, TypeError) as ex:
            results[nid] = "review"
            ed.atomic(PRIVATE / (nid + ".error.json"), dict(error=str(ex)))
        if results[nid] in {"review", "semantic"}:
            path = PRIVATE / "batch-status.json"
            index = common.read_json(path, {})
            index[nid] = dict(
                hash=ed.article(nid)["source_hash"],
                status="review" if results[nid] == "review" else "semantic",
            )
            ed.atomic(path, index)
        print(nid, results[nid], flush=True)
    return results


def correct(nid, sid, candidate, expected, owner=False, disposition="", reason=""):
    with article_lock(nid):
        return _correct(nid, sid, candidate, expected, owner, disposition, reason)


def _correct(nid, sid, candidate, expected, owner, disposition, reason):
    r = ed.article(nid)
    _, rows, _, recipe = prepare(r)
    row = next(x for x in rows if x["id"] == sid)
    path = PRIVATE / (nid + ".json")
    state = common.read_json(path)
    if (
        state["source_hash"] != r["source_hash"]
        or state["recipe"] != recipe
        or ed.digest(state["units"][sid]) != expected
    ):
        raise ValueError("原本または候補が更新されました。開き直してください")
    accept_shape(row, candidate)
    u = state["units"][sid]
    if owner:
        if (
            candidate == u.get("en")
            and reason.strip()
            and disposition in {"acceptable", "false_positive"}
            and u["state"] in {"review", "semantic", "owner", "structure"}
        ):
            u["model_review"] = u.get("review", {})
            u.update(
                disposition=disposition,
                review=dict(
                    verdict="faithful",
                    source_quote=row["source"],
                    target_quote=accept_shape(row, candidate),
                    reason=reason,
                    reviewer="Owner",
                ),
                issue="",
            )
        elif candidate != u.get("en") or u["state"] != "semantic":
            raise ValueError("表示中の意味検証済みの訳が対象です")
        u["state"] = "owner"
    else:
        u.pop("disposition", None)
        u.update(en=candidate, state="structure", issue="")
        u.pop("review", None)
        u.setdefault("history", []).append("fixed")
    state.pop("whole", None)
    u.setdefault("history", []).append(u["state"])
    ed.atomic(path, state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="+")
    parser.add_argument("--retry", action="store_true")
    args = parser.parse_args()
    from edition_gui import ensure_ollama

    ensure_ollama()
    with common.import_lock():
        batch(args.ids, retry=args.retry)
