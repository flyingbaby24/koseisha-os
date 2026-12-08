"""Checkpointed offline translation and validation of public, source-bound records."""

from __future__ import annotations
import argparse
from collections import Counter
import datetime
import json
import os
from pathlib import Path

import common
import editions as ed
import edition_segments as seg
from edition_inference import keyed

VERSION = "segments-3.1"
STATE = ed.CACHE / "structured"
COHORT = common.META / "edition-validation-cohort.json"


def context(rows):
    # Reserve room for both the outline and a sample spanning the opening to the
    # closing. A long list of headings must not displace the end of the argument.
    full = "\n".join(x["text"] for x in rows)
    if len(full) <= 3000:
        return full
    headers = [x["text"] for x in rows if x["role"] == "heading"]
    if len(headers) > 48:
        headers = [headers[round(i * (len(headers) - 1) / 47)] for i in range(48)]
    width = min(110, 1500 // max(1, len(headers)))
    outline = [s[:width] for s in headers]
    sample = [rows[round(i * (len(rows) - 1) / 15)]["text"][:105] for i in range(16)]
    return "\n".join([rows[0]["text"][:220], *outline, *sample])


def files(nid):
    folder = STATE / nid
    return (
        folder / "source-ids.json",
        folder / "checkpoint.json",
        folder / "result.json",
    )


def start(nid, force=False):
    r = ed.article(nid)
    policy = common.read_json(ed.POLICY)
    ip, cp, rp = files(nid)
    previous_plan = common.read_json(ip)
    structure = seg.plan(r, policy, previous_plan)
    terms = ed.glossary(r)
    settings = [
        VERSION,
        policy["model"],
        policy["instruction"],
        terms,
        structure["genre"],
    ]
    key = ed.digest([r["source_hash"], *settings])
    state = common.read_json(cp, {})
    if force or key != state.get("recipe"):
        old = state
        state = dict(
            id=nid,
            recipe=key,
            source_hash=r["source_hash"],
            genre=structure["genre"],
            values={},
            attempts={},
            reviews={},
            review="machine",
        )
        if (
            not force
            and previous_plan
            and old.get("source_hash") == previous_plan.get("source_hash")
            and old.get("recipe") == ed.digest([old["source_hash"], *settings])
            and previous_plan["rows"][0]["text"] == structure["rows"][0]["text"]
        ):

            def fingerprints(rows):
                return {
                    row["id"]: (
                        row["section"],
                        tuple(
                            (x["id"], x["text"]) for x in rows[max(0, j - 1) : j + 2]
                        ),
                    )
                    for j, row in enumerate(rows)
                }

            before = fingerprints(previous_plan["rows"])
            for sid, neighbours in fingerprints(structure["rows"]).items():
                if before.get(sid) == neighbours and sid in old["values"]:
                    state["values"][sid] = dict(old["values"][sid])
                    state["attempts"][sid] = old.get("attempts", {}).get(sid, 0)
                    if sid in old.get("manual", {}):
                        state.setdefault("manual", {})[sid] = ed.digest(
                            state["values"][sid]
                        )
            state["reused_from_source"] = old["source_hash"]
            state["reused_spans"] = len(state["values"])
    else:
        for row in structure["rows"]:
            sid = row["id"]
            if sid in state["values"] and sid not in state.get("manual", {}):
                state["values"][sid]["ja"] = seg.edit(row["text"], structure["genre"])
    ed.atomic(ip, structure)
    ed.atomic(cp, state)
    return r, policy, structure, state


def groups(rows, limit=10, chars=660):
    batch = []
    n = 0
    for row in rows:
        if batch and (len(batch) >= limit or n + len(row["text"]) > chars):
            yield batch
            batch = []
            n = 0
        batch.append(row)
        n += len(row["text"])
    if batch:
        yield batch


def translate(
    r, p, structure, state, selection=None, feedback=None, stop=lambda: False
):
    rows = structure["rows"]
    values = state["values"]
    cp = files(r["id"])[1]
    alltext = context(rows)
    terms = ed.glossary(r)
    kind = structure["genre"]
    needed = []
    for row in rows:
        sid = row["id"]
        s = row["text"]
        if selection is not None and sid not in selection:
            continue
        if selection is None and sid in values:
            continue
        if seg.JP.search(s):
            needed.append(row)
        else:
            values[sid] = dict(ja=seg.edit(s, kind), en=s)
    for group in groups(needed, 4 if feedback else 10):
        if stop():
            raise InterruptedError("中断しました")
        keys = {x["id"]: ed.TEXT for x in group}
        idx = {row["id"]: i for i, row in enumerate(rows)}
        targets = {x["id"]: x["text"] for x in group}
        payload = dict(
            article_title=r["title"],
            article_context=alltext,
            terminology=terms,
            before=[
                v["text"]
                for v in rows[max(0, idx[group[0]["id"]] - 2) : idx[group[0]["id"]]]
            ],
            after=[
                v["text"]
                for v in rows[idx[group[-1]["id"]] + 1 : idx[group[-1]["id"]] + 3]
            ],
            translate_only=targets,
        )
        if feedback:
            known = common.read_json(common.META / "edition-names.json", {})
            payload["repair_only_these_defects"] = {
                x["id"]: dict(
                    previous=values[x["id"]]["en"],
                    evidence=feedback[x["id"]],
                    required_names={
                        n: variants for n, variants in known.items() if n in x["text"]
                    },
                )
                for x in group
            }
        if kind not in seg.LITERARY:
            fragments = seg.inline_sentences(rows, group)
            if fragments:
                payload["inline_sentences"] = [
                    {x["id"]: x["text"] for x in sentence} for sentence in fragments
                ]
        instruction = (
            p["instruction"]
            + " "
            + seg.GENRES[kind]
            + (
                " Translate ONLY the text in each translate_only field into idiomatic English. "
                "Each key is a fixed span. Use neighbouring clauses for syntax, never move their words here. "
                "For inline_sentences, read all fragments as one sentence. Place each English phrase once, so adjoining slots read naturally after reassembly. "
                "Preserve quotation marks, attribution, first person, negation, tentativeness and rhetorical questions. "
                "Do not explain a glossary entry or add surrounding context. Return English strings keyed exactly as supplied."
            )
        )
        answer = keyed(
            p["model"], instruction, payload, "translate_only", ed.TEXT, output=2800
        )
        if set(answer) != set(keys) or any(
            not isinstance(x, str) or not x.strip() for x in answer.values()
        ):
            raise ValueError("Model returned incomplete segment IDs")
        for row in group:
            sid = row["id"]
            values[sid] = dict(ja=seg.edit(row["text"], kind), en=answer[sid].strip())
            state["attempts"][sid] = state["attempts"].get(sid, 0) + 1
        ed.atomic(cp, state)
    ed.atomic(cp, state)


def process(nid, mode, force=False, stop=lambda: False):
    import edition_certify

    if mode == "certify":
        return edition_certify.certify(nid, stop)
    if mode == "peer":
        import edition_peer

        status = edition_peer.compare(nid, stop)
        return edition_certify.certify(nid, stop) if status == "passed" else status
    r, p, structure, state = start(nid, force)
    if mode != "audit-pilot":
        translate(r, p, structure, state, stop=stop)
    if mode == "translate":
        return "translated"
    import edition_quality

    status = edition_quality.finish(r, p, structure, state, mode, stop)
    return edition_certify.certify(nid, stop) if status == "passed" else status


def run(ids, mode="verify", force=False, stop=lambda: False, log=print):
    counts = Counter()
    held = []
    for nid in ids:
        if stop():
            break
        try:
            status = process(nid, mode, force, stop)
        except InterruptedError:
            break
        except Exception as exc:
            status = "error"
            # A transient model/runtime failure remains retryable. Keep completed spans.
            if nid in ed.manifest():
                _, cp, rp = files(nid)
                state = common.read_json(cp, {})
                prior = common.read_json(rp, {})
                if mode == "peer" and prior.get("status") == "held":
                    prior["peer_error"] = str(exc)
                    ed.atomic(rp, prior)
                    counts["held"] += 1
                    log(
                        nid
                        + " held (independent comparison incomplete: "
                        + str(exc)
                        + ")"
                    )
                    continue
                if mode != "translate":
                    published = ed.EDITIONS / (nid + ".json")
                    if published.is_file():
                        rp.parent.mkdir(parents=True, exist_ok=True)
                        os.replace(published, STATE / nid / "withdrawn-edition.json")
                ed.atomic(
                    rp,
                    dict(
                        id=nid,
                        source_hash=state.get("source_hash"),
                        status=status,
                        issues=[dict(code=type(exc).__name__, detail=str(exc))],
                    ),
                )
        counts[status] += 1
        if status == "held":
            held.append(nid)
        STATE.mkdir(parents=True, exist_ok=True)
        with (STATE / "events.jsonl").open("a", encoding="utf8") as stream:
            stream.write(
                json.dumps(
                    dict(
                        time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        article=nid,
                        mode=mode,
                        status=status,
                    ),
                    ensure_ascii=False,
                )
                + "\n"
            )
        log(nid + " " + status)
    if held and mode in {"verify", "audit-pilot"} and not stop():
        second = run(held, "peer", False, stop, log)
        counts["held"] -= sum(second.values())
        counts.update(second)
    return {k: v for k, v in counts.items() if v}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--cohort", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--continue-after-cohort", action="store_true")
    parser.add_argument(
        "--mode",
        choices=["verify", "audit-pilot", "translate", "peer", "certify"],
        default="verify",
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--stop-file", type=Path)
    a = parser.parse_args()
    ids = a.ids or (
        common.read_json(COHORT)
        if a.cohort
        else common.read_json(ed.POLICY)["pilot"]
        if a.pilot
        else []
    )
    if a.continue_after_cohort and (ids or a.force or a.mode != "verify"):
        parser.error(
            "--continue-after-cohort evaluates the saved cohort without replacing it"
        )
    if not ids and not a.continue_after_cohort:
        parser.error("Select public article IDs, --pilot or --cohort")
    with common.import_lock():
        stop = a.stop_file.exists if a.stop_file else lambda: False
        if a.ids and a.mode == "verify" and set(a.ids) == set(ed.manifest()):
            import edition_cohort

            if not edition_cohort.qualifies(
                edition_cohort.evaluate(),
                common.read_json(STATE / "cohort-sample.json", {}),
            ):
                print("全体展開の基準を満たしていません。")
                return 1
        if a.continue_after_cohort:
            import edition_cohort

            return int(bool(edition_cohort.continue_batch(stop).get("error")))
        result = run(ids, a.mode, a.force, stop, log=lambda s: print(s, flush=True))
        print(result)
        if stop():
            print("中断しました。完了区間を保存しました。")
        return int(bool(result.get("error")))


if __name__ == "__main__":
    raise SystemExit(main())
