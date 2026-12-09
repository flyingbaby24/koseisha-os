"""Resumable local candidate generation. Public receipts are issued by the review GUI."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

import common
import editions as ed
import edition_direct as direct
import edition_abstracts as abstracts

ROOT = ed.CACHE / "queue"
STATE = ROOT / "progress.json"
PAUSE = ROOT / "pause"
BUILD = common.OUT / "data" / "edition-progress.json"


def read():
    return common.read_json(STATE, {})


def launch(stream="both"):
    ROOT.mkdir(parents=True, exist_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with (ROOT / "worker.log").open("ab") as log:
        return subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "--stream", stream],
            cwd=common.REPO,
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            creationflags=flags,
        ).pid


def pause():
    ROOT.mkdir(parents=True, exist_ok=True)
    PAUSE.touch()


def gpu():
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return [int(v.strip()) for v in out.splitlines()[0].split(",")]
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def summary(state):
    jobs = list(state.get("jobs", {}).values())
    metrics = {}
    for key in ("full", "abstract"):
        pending = [j for j in jobs if j[key] not in {"candidate", "published"}]
        completed = [
            j
            for j in jobs
            if j.get(key + "_seconds", 0)
            and (
                j[key] == "candidate"
                or (key == "full" and j.get("full_observed_chars", 0) > 0)
            )
            and j.get(key + "_timed", True)
        ]
        secs = sum(j[key + "_seconds"] for j in completed)
        chars = sum(
            j.get(key + "_observed_chars", j[key + "_chars"]) for j in completed
        )
        remaining_chars = sum(
            max(0, j[key + "_chars"] - j.get(key + "_observed_chars", 0))
            for j in pending
        )
        rate = chars / secs if secs else None
        metrics[key] = dict(
            total=len(jobs),
            remaining=len(pending),
            published=sum(
                bool(j.get(key + "_public", j[key] == "published")) for j in jobs
            ),
            candidates=sum(j[key] == "candidate" for j in jobs),
            review=sum(j.get(key + "_review") == "review" for j in jobs),
            chars_per_second=round(rate, 2) if rate else None,
            eta_hours=round(remaining_chars / rate / 3600, 2) if rate else None,
        )
    return metrics


def observe(job, rows, checkpoint):
    job["full_chars"] = sum(len(row["source"]) for row in rows)
    job["full_observed_chars"] = sum(
        len(row["source"])
        for row in rows
        if checkpoint["units"].get(row["id"], {}).get("en")
    )


def scan(state, progress):
    previous = state.get("jobs", {})
    jobs = {}
    for nid, entry in ed.manifest().items():
        j = dict(previous.get(nid, {}))
        if j.get("hash") != entry["source_hash"] or j.get("pipeline") != direct.RECIPE:
            j = dict(hash=entry["source_hash"], pipeline=direct.RECIPE, full="pending")
        try:
            r = ed.article(nid)
        except (OSError, ValueError, KeyError, TypeError) as error:
            jobs[nid] = dict(
                j,
                full="hold",
                abstract="hold",
                full_chars=0,
                abstract_chars=0,
                source_error=str(error),
            )
            continue
        j["full_chars"] = max(1, len(direct.visible(r["html"])) + len(r["title"]))
        # The build invalidates public paths on source changes.
        current = progress.get(nid, {}).get("hash") == j["hash"]
        j["full_public"] = bool(
            current and (common.OUT / "en/articles" / nid / "index.html").is_file()
        )
        try:
            prior = common.read_json(direct.PRIVATE / (nid + ".json"), {})
            if prior.get("source_hash") == j["hash"] and prior.get("units"):
                _, rows, _, recipe = direct.prepare(r)
                if prior.get("recipe") == recipe:
                    observe(j, rows, prior)
                    units = list(prior["units"].values())
                    j["full"] = (
                        "candidate" if all(u.get("en") for u in units) else "partial"
                    )
                    j["full_review"] = (
                        "pending"
                        if any(
                            u["state"]
                            in {"structure", "pending", "translated", "fixed"}
                            for u in units
                        )
                        else "review"
                        if any(u["state"] == "review" for u in units)
                        else "semantic"
                        if prior.get("whole", {}).get("verdict") == "faithful"
                        else "pending"
                    )
                else:
                    j["full"] = "pending"
            else:
                j["full"] = "pending"
        except (OSError, ValueError, KeyError, TypeError) as error:
            j.update(full="hold", full_review="review", full_error=str(error))
        try:
            a = abstracts.read(r, progress)
            if j.get("abstract_signature") != a["signature"]:
                j.pop("abstract_error", None)
            j.update(
                abstract_signature=a["signature"],
                abstract_chars=len(a["source"]["title"])
                + sum(map(len, a["source"]["passages"])),
                abstract=abstracts.stage(a),
                abstract_review=a.get("status"),
                abstract_seconds=a.get("seconds", 0),
            )
            j["abstract_public"] = bool(abstracts.published(r, progress))
        except (OSError, TypeError, ValueError, KeyError) as e:
            j.update(abstract="hold", abstract_chars=0, abstract_error=str(e))
        jobs[nid] = j
    state["jobs"] = jobs


def flush(state, **updates):
    state.update(updates, updated=time.time())
    state["metrics"] = summary(state)
    ed.atomic(STATE, state)


def run(limit=None, stream="both"):
    from edition_gui import ensure_ollama

    ROOT.mkdir(parents=True, exist_ok=True)
    with common.import_lock(ROOT / "worker.lock"):
        PAUSE.unlink(missing_ok=True)
        ensure_ollama()
        state = read()
        progress = common.read_json(BUILD, {})
        scan(state, progress)
        flush(state, status="running", pid=os.getpid(), active=None, vram=gpu())
        attempts = set()
        count = 0
        stamp = BUILD.stat().st_mtime_ns
        try:
            while not PAUSE.exists() and (limit is None or count < limit):
                jobs = state["jobs"]
                # Interleave both streams so long texts cannot starve shorter abstracts.
                keys = {
                    "both": ("full", "abstract", "verify"),
                    "full": ("full",),
                    "abstract": ("abstract", "verify"),
                }[stream]
                selected = []
                for offset in range(len(keys)):
                    task = keys[(count + offset) % len(keys)]
                    for nid, j in jobs.items():
                        if (task, nid) in attempts:
                            continue
                        ready = (
                            (
                                j["abstract"] == "candidate"
                                and j.get("abstract_review") == "candidate"
                            )
                            if task == "verify"
                            else j[task] in {"pending", "partial"}
                            or (
                                task == "full"
                                and j[task] == "candidate"
                                and j.get("full_review") == "pending"
                            )
                        )
                        if not ready:
                            continue
                        selected.append(nid)
                        if task == "full" or len(selected) >= 4:
                            break
                    if selected:
                        break
                if not selected:
                    break
                attempts.update((task, n) for n in selected)
                flush(state, active=[task, *selected], vram=gpu())
                try:
                    start = time.monotonic()
                    if task == "full":
                        nid = selected[0]
                        prior = common.read_json(direct.PRIVATE / (nid + ".json"), {})
                        if "full_timed" not in jobs[nid]:
                            jobs[nid]["full_timed"] = not any(
                                u.get("en") for u in prior.get("units", {}).values()
                            )
                        missing = {
                            sid
                            for sid, u in prior.get("units", {}).items()
                            if not u.get("en")
                        }
                        result = direct.run(
                            nid, PAUSE.exists, retry=missing, candidate_only=True
                        )
                        candidate = common.read_json(
                            direct.PRIVATE / (nid + ".json"), {}
                        )
                        if candidate.get("units"):
                            observe(
                                jobs[nid], direct.prepare(ed.article(nid))[1], candidate
                            )
                        complete = bool(candidate.get("units")) and all(
                            u.get("en") for u in candidate["units"].values()
                        )
                        jobs[nid].update(
                            full="candidate" if complete else "partial",
                            full_review=result,
                        )
                    else:
                        rows = [ed.article(n) for n in selected]
                        (
                            abstracts.validate
                            if task == "verify"
                            else abstracts.generate
                        )(rows, progress)
                        for r in rows:
                            a = abstracts.read(r, progress)
                            jobs[r["id"]].update(
                                abstract=abstracts.stage(a),
                                abstract_review=a["status"],
                                abstract_seconds=a.get("seconds", 0),
                            )
                except InterruptedError:
                    break
                except (Exception, SystemExit) as e:
                    for nid in selected:
                        jobs[nid][task + "_error"] = str(e)
                finally:
                    if task == "full":
                        job = jobs[selected[0]]
                        job["full_seconds"] = round(
                            job.get("full_seconds", 0) + time.monotonic() - start, 2
                        )
                count += 1
                flush(state, active=None, vram=gpu())
                if BUILD.stat().st_mtime_ns != stamp:
                    stamp = BUILD.stat().st_mtime_ns
                    progress = common.read_json(BUILD, {})
                    scan(state, progress)
        finally:
            flush(
                state,
                status="paused"
                if PAUSE.exists() or limit is not None
                else "finished-pass",
                active=None,
                vram=gpu(),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--stream", choices=["both", "full", "abstract"], default="both"
    )
    args = parser.parse_args()
    run(args.limit, args.stream)
