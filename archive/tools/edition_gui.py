"""Edition review in the existing Windows import manager."""

import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
import uuid
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from urllib.request import urlopen

import common
import editions
import edition_pipeline as pipeline
import edition_direct as direct
import edition_tracks as tracks
import edition_queue as worker
import edition_abstracts as abstracts
from edition_certify import publishable
from edition_quality import LABELS


def ensure_ollama():
    port = int(os.environ.get("JINN_OLLAMA_PORT", "11462"))

    def online():
        try:
            with urlopen(f"http://127.0.0.1:{port}/api/tags", timeout=1) as r:
                return r.status == 200
        except OSError:
            return False

    if online():
        return
    exe = (
        os.environ.get("JINN_OLLAMA_EXE")
        or shutil.which("ollama")
        or "D:/AI/Shared/Runtimes/ollama-0.34.4/ollama.exe"
    )
    env = dict(os.environ, OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_NO_CLOUD="1")
    shared = Path("D:/AI/Shared/Models/LLM/ollama-store")
    if shared.is_dir():
        env.setdefault("OLLAMA_MODELS", str(shared))
    subprocess.Popen(
        [exe, "serve"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    for _ in range(60):
        if online():
            return
        time.sleep(0.5)
    raise RuntimeError("ローカルOllamaの起動を確認できませんでした")


class EditionManager:
    def __init__(self, parent):
        self.top = tk.Toplevel(parent)
        self.top.title("Knowledge Archive | 整理・翻訳・品質管理")
        self.top.geometry("1040x690")
        self.stop = threading.Event()
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.top.protocol("WM_DELETE_WINDOW", self.close)
        bar = ttk.Frame(self.top)
        bar.pack(fill="x")
        for label, cmd in [
            ("初期記事を選択", self.pilot),
            (
                "追加50件",
                lambda: self.rows.selection_set(common.read_json(pipeline.COHORT)),
            ),
            ("全件を選択", lambda: self.rows.selection_set(self.rows.get_children())),
            ("直訳を生成・再開", self.direct_batch),
            ("直訳の要確認区間を再生成", lambda: self.direct_batch(True)),
            ("中断", self.stop.set),
            ("旧方式の50件評価", self.cohort),
            ("モデル・指示", self.policy),
            ("関係解析", self.relate),
            ("静的サイト生成", self.build),
        ]:
            ttk.Button(bar, text=label, command=cmd).pack(side="left")
        self.rows = ttk.Treeview(
            self.top, columns=("id", "state", "title"), show="headings", height=13
        )
        for col, label, width in [
            ("id", "記事ID", 120),
            ("state", "処理・確認状態", 185),
            ("title", "原題", 640),
        ]:
            self.rows.heading(col, text=label)
            self.rows.column(col, width=width)
        self.rows.pack(fill="both", expand=True)
        stages = ttk.Frame(self.top)
        stages.pack(fill="x")
        for label, command in [
            ("日本語推敲", self.polish_batch),
            ("推敲差分", self.polish_review),
        ]:
            ttk.Button(stages, text=label, command=command).pack(side="left")
        for label, command in [
            ("工程別進捗", self.track_progress),
            ("要旨の抽出箇所を更新", self.extracts),
            ("直訳区間の対照・修正", self.direct_editor),
        ]:
            ttk.Button(stages, text=label, command=command).pack(side="left")
        bar = ttk.Frame(self.top)
        bar.pack(fill="x")
        for label, cmd in [
            ("区間対照・修正", self.segment_editor),
            ("確認待ち", self.queue),
            ("要旨・論点・訳注", self.metadata),
            ("用語候補・辞典", self.terms),
            ("旧方式の候補を再検証", self.run),
            ("品質確認済み", lambda: self.review("quality")),
            ("Owner承認", lambda: self.review("owner")),
        ]:
            ttk.Button(bar, text=label, command=cmd).pack(side="left")
        workers = ttk.Frame(self.top)
        workers.pack(fill="x")
        for label, cmd in [
            ("全件候補生成・再開", self.start_queue),
            ("バックグラウンド中断", worker.pause),
            ("英語要旨の対照・承認", self.abstract_editor),
            ("全文の公開承認", self.approve_full),
            ("候補の確認待ち", self.candidate_review),
        ]:
            ttk.Button(workers, text=label, command=cmd).pack(side="left")
        self.measure = ttk.Label(self.top, justify="left")
        self.measure.pack(anchor="w")
        self.monitor()
        self.log = tk.Text(self.top, height=9, wrap="word")
        self.log.pack(fill="both")
        self.refresh()

    def start_queue(self):
        pid = worker.launch()
        self.message(f"非公開候補キューを起動しました（要求PID {pid}）")

    def monitor(self):
        state = worker.read()
        parts = []
        for key, label in (("full", "全文"), ("abstract", "英語要旨")):
            m = state.get("metrics", {}).get(key)
            if m:
                speed = m["chars_per_second"]
                eta = m["eta_hours"]
                parts.append(
                    f"{label}　残り {m['remaining']}/{m['total']}件　"
                    + (
                        f"{speed}原文字/秒　推定 {eta}時間"
                        if speed
                        else "速度・所要時間を計測中"
                    )
                )
        if state.get("vram"):
            parts.append("GPU全体 " + "/".join(map(str, state["vram"])) + " MiB")
        self.measure.configure(
            text="　".join(parts)
            + "　"
            + str(state.get("status", "未起動"))
            + "　"
            + str(state.get("active") or "")
        )
        self.top.after(5000, self.monitor)

    def candidate_review(self):
        win = tk.Toplevel(self.top)
        win.title("非公開候補の確認待ち")
        tree = ttk.Treeview(
            win, columns=("track", "id", "reason"), show="headings", height=20
        )
        for key, label, width in (
            ("track", "工程", 85),
            ("id", "記事ID", 125),
            ("reason", "根拠・区分", 680),
        ):
            tree.heading(key, text=label)
            tree.column(key, width=width)
        tree.pack(fill="both", expand=True)
        progress = common.read_json(worker.BUILD, {})
        items = []
        for nid in self.data:
            r = None
            try:
                path = direct.PRIVATE / (nid + ".json")
                if path.is_file():
                    d = common.read_json(path)
                    if d.get("source_hash") == self.data[nid]["source_hash"]:
                        kinds = {
                            direct.triage(u)
                            for u in d.get("units", {}).values()
                            if u.get("state") == "review"
                        }
                        if kinds:
                            items.append(
                                (
                                    0
                                    if kinds
                                    & {"omission", "mistranslation", "structure"}
                                    else 2,
                                    "全文",
                                    nid,
                                    "、".join(
                                        direct.DISPOSITIONS.get(k, k)
                                        for k in sorted(kinds)
                                    ),
                                )
                            )
                if (abstracts.PRIVATE / (nid + ".json")).is_file():
                    r = editions.article(nid)
                    a = abstracts.read(r, progress)
                    if a["status"] not in {"owner", "quality"} and (
                        a.get("flags") or a["status"] in {"review", "incomplete"}
                    ):
                        flags = a.get("flags", [])
                        items.append(
                            (
                                0
                                if set(flags)
                                & {"missing", "structure", "number_date", "omission"}
                                else 1,
                                "英語要旨",
                                nid,
                                "、".join(flags)
                                or a.get("review", {}).get("reason", "根拠を確認"),
                            )
                        )
            except (TypeError, ValueError, KeyError, OSError) as error:
                items.append((0, "記録", nid, str(error)))
        for _, kind, nid, why in sorted(items):
            tree.insert("", "end", values=(kind, nid, why))

        def open_item(event=None):
            if not tree.selection():
                return
            kind, nid, _ = tree.item(tree.selection()[0], "values")
            self.rows.selection_set(nid)
            self.rows.see(nid)
            if kind == "全文":
                self.direct_editor()
            if kind == "英語要旨":
                self.abstract_editor()

        tree.bind("<Double-1>", open_item)
        ttk.Button(win, text="選択した候補を原文と対照", command=open_item).pack()

    def approve_full(self):
        ids = self.rows.selection()
        if len(ids) != 1:
            return
        nid = ids[0]
        state = common.read_json(direct.PRIVATE / (nid + ".json"), {})
        if not state:
            return self.message("全文候補がありません")
        note = simpledialog.askstring(
            "全文の公開承認",
            "日英対照後、記事全体の文脈を確認した根拠を記入してください",
            parent=self.top,
        )
        if note:
            try:
                with common.import_lock():
                    direct.approve_article(nid, editions.digest(state), note)
                self.message(
                    nid + " の全文公開を承認しました。静的サイト生成で反映します。"
                )
            except (ValueError, SystemExit) as e:
                self.message(str(e))

    def abstract_editor(self):
        ids = self.rows.selection()
        if len(ids) != 1:
            return
        nid = ids[0]
        r = editions.article(nid)
        progress = common.read_json(worker.BUILD, {})
        try:
            state = abstracts.read(r, progress)
        except ValueError as e:
            return self.message(str(e))
        if not state.get("candidate"):
            return self.message("英語要旨候補は未生成です")
        win = tk.Toplevel(self.top)
        win.title("英語要旨を原文と対照 · " + nid)
        texts = []
        candidate = state["candidate"] if isinstance(state["candidate"], dict) else {}
        passages = candidate.get("passages", [])
        translated = [candidate.get("title", "")] + (
            passages if isinstance(passages, list) else []
        )
        for index, a in enumerate([r["title"], *state["source"]["passages"]]):
            b = (
                translated[index]
                if index < len(translated) and isinstance(translated[index], str)
                else ""
            )
            ttk.Label(win, text=a, wraplength=790).pack(anchor="w")
            box = tk.Text(win, height=3, width=95, wrap="word")
            box.insert("1.0", b)
            box.pack()
            texts.append(box)
        ttk.Label(
            win,
            text=str(state.get("flags", [])) + " " + str(state.get("review", {})),
            wraplength=790,
        ).pack()

        def save(publish=False):
            values = [t.get("1.0", "end-1c") for t in texts]
            candidate = dict(title=values[0], passages=values[1:])
            note = (
                simpledialog.askstring(
                    "原文照合", "確認の根拠を記入してください", parent=win
                )
                if publish
                else ""
            )
            if publish and not note:
                return
            try:
                with common.import_lock():
                    if publish:
                        abstracts.approve(
                            r,
                            progress,
                            candidate,
                            "Owner",
                            note,
                            editions.digest(state),
                            owner=True,
                        )
                    else:
                        abstracts.edit(r, progress, candidate, editions.digest(state))
                win.destroy()
            except (ValueError, SystemExit) as e:
                messagebox.showerror("保存", str(e), parent=win)

        ttk.Button(win, text="非公開で修正を保存", command=save).pack(side="left")
        ttk.Button(win, text="Ownerとして公開承認", command=lambda: save(True)).pack(
            side="left"
        )

    def track_progress(self):
        data = common.read_json(common.OUT / "data" / "edition-progress.json", {})
        win = tk.Toplevel(self.top)
        win.title("記事別の工程と確認状態")
        cols = ("id", *tracks.LABELS)
        tree = ttk.Treeview(win, columns=cols, show="headings", height=20)
        for key in cols:
            tree.heading(key, text=tracks.LABELS.get(key, "記事ID"))
            tree.column(key, width=125)
        tree.pack(fill="both", expand=True)
        jobs = worker.read().get("jobs", {})
        for nid in self.rows.selection() or self.rows.get_children():
            record = data.get(nid, {})
            states = (
                record.get("stages", {})
                if record.get("hash") == self.data[nid]["source_hash"]
                else {}
            )
            values = [tracks.STATES.get(states.get(k), "未処理") for k in tracks.LABELS]
            live = direct.status(direct.PRIVATE / (nid + ".json"))
            if live:
                values[2] += " · " + " / ".join(
                    tracks.STATES[s] + str(n) for s, n in live.items()
                )
            job = jobs.get(nid, {})
            if job.get("hash") == self.data[nid]["source_hash"]:
                values[3] += " / 英語要旨 " + {
                    "candidate": "候補あり",
                    "pending": "未生成",
                    "published": "公開承認済み",
                    "hold": "要確認",
                }.get(job.get("abstract"), "未生成")
            tree.insert("", "end", values=(nid, *values))

    def polish_batch(self):
        ids = list(self.rows.selection())
        if not ids:
            return

        def run():
            ensure_ollama()
            count = 0
            held = []
            with common.import_lock():
                for nid in ids:
                    if self.stop.is_set():
                        break
                    try:
                        tracks.polish_article(nid, self.stop.is_set)
                        count += 1
                    except InterruptedError:
                        break
                    except (ValueError, OSError, KeyError) as ex:
                        held.append(f"{nid}: {ex}")
            return f"日本語推敲 {count}件　" + "\n".join(held)

        self.submit(run)

    def polish_review(self):
        ids = self.rows.selection()
        if len(ids) != 1:
            return
        nid = ids[0]
        data = common.read_json(
            editions.CACHE / "copyedit-review" / (nid + ".json"), {}
        )
        if not data.get("changes"):
            return self.message("確認対象の推敲差分はありません")
        win = tk.Toplevel(self.top)
        win.title("日本語推敲の差分")
        body = tk.Text(win, wrap="word", width=90)
        body.pack(fill="both", expand=True)
        for x in data["changes"]:
            body.insert(
                "end", f"{x['slot']}　原文　{x['original']}\n推敲　{x['candidate']}\n\n"
            )
        body.configure(state="disabled")

        def approve():
            try:
                with common.import_lock():
                    tracks.approve_polish(nid, editions.digest(data))
            except (ValueError, SystemExit) as ex:
                return self.message(str(ex))
            self.message("日本語推敲のOwner確認を記録しました")
            win.destroy()

        ttk.Button(
            win, text="Ownerとして表示した推敲差分を承認する", command=approve
        ).pack()

    def direct_batch(self, retry=False):
        ids = list(self.rows.selection())
        if not ids:
            return

        def run():
            ensure_ollama()
            with common.import_lock():
                result = direct.batch(ids, self.stop.is_set, retry)
            return f"原文直訳 {len(result)}件。静的サイト生成で配信候補を更新します。"

        self.submit(run)

    def direct_editor(self):
        ids = self.rows.selection()
        if len(ids) != 1:
            return
        nid = ids[0]
        path = direct.PRIVATE / (nid + ".json")
        state = common.read_json(path, {})
        r = editions.article(nid)
        if state.get("source_hash") != r["source_hash"]:
            return self.message("現在の原本の直訳候補がありません")
        _, rows, _, _ = direct.prepare(r)
        win = tk.Toplevel(self.top)
        win.title(r["title"] + " · 原文直訳")
        box = tk.Listbox(win, width=105, height=12, exportselection=False)
        box.pack(fill="both", expand=True)
        fields = tk.Text(win, height=7, wrap="word")
        fields.pack(fill="x")
        target = tk.Text(win, height=4, wrap="word")
        target.pack(fill="x")

        def refresh():
            nonlocal state
            state = common.read_json(path)
            box.delete(0, "end")
            for x in displayed:
                u = state["units"][x["id"]]
                box.insert(
                    "end",
                    direct.DISPOSITIONS.get(direct.triage(u), tracks.STATES[u["state"]])
                    + "　"
                    + x["source"][:70],
                )

        def show(event=None):
            if not box.curselection():
                return
            x = displayed[box.curselection()[0]]
            u = state["units"][x["id"]]
            fields.delete("1.0", "end")
            fields.insert(
                "1.0",
                x["source"]
                + "\n"
                + x["protected"]
                + "\n"
                + str(u.get("issue") or u.get("review", {}).get("reason", "")),
            )
            target.delete("1.0", "end")
            target.insert("1.0", u.get("en", ""))

        def save(owner=False):
            if not box.curselection():
                return
            index = box.curselection()[0]
            sid = displayed[index]["id"]
            try:
                with common.import_lock():
                    direct.correct(
                        nid,
                        sid,
                        target.get("1.0", "end-1c"),
                        editions.digest(state["units"][sid]),
                        owner,
                    )
            except (ValueError, SystemExit) as e:
                return messagebox.showerror("保存", str(e), parent=win)
            refresh()
            box.selection_set(index)
            show()

        priority = {"mistranslation": 0, "structure": 0, "omission": 0, "uncertain": 1}
        displayed = sorted(
            rows, key=lambda x: priority.get(direct.triage(state["units"][x["id"]]), 2)
        )
        category = ttk.Combobox(
            win, state="readonly", values=list(direct.DISPOSITIONS.values())
        )
        category.set(direct.DISPOSITIONS["uncertain"])
        category.pack()

        def classify():
            if not box.curselection():
                return
            sid = displayed[box.curselection()[0]]["id"]
            reason = simpledialog.askstring(
                "原文と訳文の照合", "根拠と該当箇所を記入してください", parent=win
            )
            if not reason:
                return
            try:
                code = next(
                    k for k, v in direct.DISPOSITIONS.items() if v == category.get()
                )
                direct.classify(
                    nid, sid, editions.digest(state["units"][sid]), code, reason
                )
                refresh()
            except (ValueError, SystemExit) as e:
                messagebox.showerror("照合", str(e), parent=win)

        ttk.Button(win, text="区間の判定を保存", command=classify).pack(side="left")

        def regenerate():
            if not box.curselection():
                return
            sid = displayed[box.curselection()[0]]["id"]

            def go():
                ensure_ollama()
                return direct.run(nid, self.stop.is_set, {sid})

            self.submit(go)

        ttk.Button(win, text="選択した問題区間を再生成", command=regenerate).pack(
            side="left"
        )
        box.bind("<<ListboxSelect>>", show)
        ttk.Button(win, text="修正を保存して再検証対象にする", command=save).pack(
            side="left"
        )
        ttk.Button(
            win, text="Ownerとしてこの区間を確認", command=lambda: save(True)
        ).pack(side="left")
        refresh()

    def refresh(self):
        self.data = editions.manifest()
        dashboard = common.read_json(common.OUT / "data" / "edition-progress.json", {})
        for nid in self.data:
            r = common.read_json(common.ARTICLES / (nid + ".json"))
            d = common.read_json(editions.EDITIONS / (nid + ".json"))
            report = common.read_json(pipeline.files(nid)[2], {})
            state = (
                "確認待ち · " + str(len(report.get("issues", [])))
                if report.get("status") in {"held", "error"}
                and report.get("source_hash") == r["source_hash"]
                else "未生成"
                if not d
                else "原本変更"
                if d["source_hash"] != r["source_hash"]
                else "公開前の独立照合待ち"
                if not publishable(r, d)
                else d["review"] + f" · 指摘 {len(d['issues'])}"
            )
            values = (nid, state, r["title"])
            published = dashboard.get(nid, {})
            if published.get("hash") == r["source_hash"]:
                stages = published["stages"]
                values = (
                    nid,
                    "体裁 "
                    + tracks.STATES[stages["layout"]]
                    + " / 英 "
                    + tracks.STATES[stages["english"]],
                    r["title"],
                )
            if self.rows.exists(nid):
                self.rows.item(nid, values=values)
            else:
                self.rows.insert("", "end", iid=nid, values=values)

    def message(self, line):
        self.log.insert("end", line + "\n")
        self.log.see("end")
        editions.CACHE.mkdir(parents=True, exist_ok=True)
        with (editions.CACHE / "operations.log").open("a", encoding="utf8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")

    def submit(self, fn):
        if self.future and not self.future.done():
            return
        self.stop.clear()
        self.future = self.pool.submit(fn)
        self.poll()

    def poll(self):
        if not self.future.done():
            self.top.after(300, self.poll)
            return
        try:
            self.message(str(self.future.result()))
        except BaseException as e:
            self.message(str(e))
        self.refresh()

    def pilot(self):
        self.rows.selection_set(
            [n for n in common.read_json(editions.POLICY)["pilot"] if n in self.data]
        )

    def cohort(self):
        import edition_cohort

        gate = edition_cohort.evaluate()
        win = tk.Toplevel(self.top)
        win.title("追加50件の評価")
        ttk.Label(
            win,
            text=f"判定完了 {gate['completed']}/50　合格 {gate['passed']}/50　展開基準 {gate['required']}/50",
        ).pack()
        choices = tk.Listbox(win, selectmode="extended", width=85, height=9)
        choices.pack(fill="both", expand=True)
        ids = common.read_json(pipeline.COHORT)
        for n in ids:
            prefix = "品質確認済み　" if n in gate["reviewed"] else ""
            choices.insert("end", prefix + self.rows.item(n, "values")[2])
        major = tk.BooleanVar(win, value=False)
        ttk.Checkbutton(
            win, text="合格候補の対照で重大な意味変更を検出した", variable=major
        ).pack(anchor="w")

        def save():
            checked = [ids[j] for j in choices.curselection()]
            reason = simpledialog.askstring(
                "抽出確認の記録", "対照した箇所と結果", parent=win
            )
            if not reason:
                return
            try:
                with common.import_lock():
                    fresh = edition_cohort.evaluate()
                    if gate["fingerprint"] != fresh["fingerprint"]:
                        raise ValueError("候補が更新されています。開き直してください")
                    edition_cohort.record_sample(fresh, checked, major.get(), reason)
                self.message("抽出確認を記録しました")
            except (ValueError, SystemExit) as e:
                self.message(str(e))

        ttk.Button(win, text="選択した記事の抽出確認を記録", command=save).pack()

        def resume():
            current = edition_cohort.evaluate()
            if not edition_cohort.qualifies(
                current, common.read_json(pipeline.STATE / "cohort-sample.json", {})
            ):
                return self.message("全体展開の基準を満たしていません")
            win.destroy()
            self.run(remaining=True)

        ttk.Button(win, text="基準を照合して残りを開始・再開", command=resume).pack()

    def run(self, force=False, remaining=False):
        ids = list(self.rows.selection())
        if not ids and not remaining:
            return
        if not remaining and set(ids) == set(self.data):
            import edition_cohort

            if not edition_cohort.qualifies(
                edition_cohort.evaluate(),
                common.read_json(pipeline.STATE / "cohort-sample.json", {}),
            ):
                return self.message(
                    "全体展開の基準を満たしていません。「全体展開の判定」を確認してください。"
                )
            remaining = not force
        if force and not messagebox.askyesno(
            "再生成",
            "選択した派生版を置き換え、確認状態を機械検証に戻しますか？",
            parent=self.top,
        ):
            return

        def batch():
            ensure_ollama()
            pipeline.STATE.mkdir(parents=True, exist_ok=True)
            stop_file = pipeline.STATE / ("stop-" + uuid.uuid4().hex)
            python = os.environ.get(
                "JINN_EMBED_PYTHON",
                "D:/AI/JinnHarness/backend/.venv/Scripts/python.exe",
            )
            try:
                return self.run_helper(
                    [
                        python,
                        "-X",
                        "utf8",
                        str(common.ARCHIVE / "tools" / "edition_pipeline.py"),
                        "--stop-file",
                        str(stop_file),
                        *(["--force"] if force else []),
                        *(["--continue-after-cohort"] if remaining else ids),
                    ],
                    stop_file,
                )
            finally:
                stop_file.unlink(missing_ok=True)

        self.submit(batch)

    def one(self):
        ids = self.rows.selection()
        if len(ids) != 1:
            raise ValueError("1記事を選択してください")
        r = editions.article(ids[0])
        p = editions.EDITIONS / (ids[0] + ".json")
        d = common.read_json(p)
        if not d or d["source_hash"] != r["source_hash"]:
            raise ValueError("現在の原本に対応する派生版がありません")
        return r, p, d

    def queue(self):
        entries = []
        for nid, article in self.data.items():
            ip, _, rp = pipeline.files(nid)
            report = common.read_json(rp, {})
            if report.get("source_hash") != article["source_hash"]:
                continue
            for issue in report.get("issues", []):
                rank = 1 if issue.get("actionable", True) else 3
                entries.append(
                    (
                        rank,
                        nid,
                        issue.get("id", ""),
                        issue["code"],
                        issue.get("detail", ""),
                    )
                )
            if report.get("terms"):
                rows = common.read_json(ip)["rows"]
                for term in report["terms"]:
                    sid = next(
                        (row["id"] for row in rows if row["slot"] in term["slots"]), ""
                    )
                    entries.append((2, nid, sid, "用語候補", term["ja"]))
        entries.sort()
        ids = list(dict.fromkeys(e[1] for e in entries))
        self.rows.selection_set(ids)
        self.message(f"確認対象 {len(ids)}記事・{len(entries)}箇所")
        if not entries:
            return
        self.rows.see(ids[0])
        win = tk.Toplevel(self.top)
        win.title("確認待ちの箇所")
        table = ttk.Treeview(
            win, columns=("priority", "title", "reason"), show="headings", height=18
        )
        for key, label, width in [
            ("priority", "優先度", 82),
            ("title", "記事", 285),
            ("reason", "照合する箇所", 550),
        ]:
            table.heading(key, text=label)
            table.column(key, width=width)
        table.pack(fill="both", expand=True)
        for index, (rank, nid, sid, code, detail) in enumerate(entries):
            table.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    ("要照合", "用語候補", "根拠未確定")[rank - 1],
                    self.rows.item(nid, "values")[2],
                    LABELS.get(code, code) + "  " + detail,
                ),
            )

        def open_pair(event=None):
            if not table.selection():
                return
            _, nid, sid, _, _ = entries[int(table.selection()[0])]
            self.rows.selection_set(nid)
            self.rows.see(nid)
            self.segment_editor(sid)

        table.selection_set("0")
        table.bind("<Double-1>", open_pair)
        table.bind("<Return>", open_pair)
        ttk.Button(win, text="原文と候補を開く", command=open_pair).pack()

    def segment_editor(self, focus=None):
        selected = self.rows.selection()
        if len(selected) != 1:
            return self.message("1記事を選択してください")
        nid = selected[0]
        ip, cp, rp = pipeline.files(nid)
        structure = common.read_json(ip)
        state = common.read_json(cp)
        report = common.read_json(rp, {})
        if not structure or not state:
            return self.message("差分生成・再開で区間を準備してください")
        if structure["source_hash"] != editions.article(nid)["source_hash"]:
            return self.message("原文が更新されています")
        flags = {}
        priority = {}
        for issue in report.get("issues", []):
            sid = issue.get("id")
            rank = 1 if issue.get("actionable", True) else 3
            priority[sid] = min(priority.get(sid, rank), rank)
            flags.setdefault(issue.get("id"), []).append(
                ("要照合" if rank == 1 else "根拠未確定")
                + " · "
                + LABELS.get(issue["code"], issue["code"])
                + "  "
                + issue.get("detail", "")
            )
        term_slots = {i for term in report.get("terms", []) for i in term["slots"]}
        rows = sorted(
            structure["rows"],
            key=lambda x: (
                min(priority.get(x["id"], 4), 2 if x["slot"] in term_slots else 4),
                x["slot"],
            ),
        )
        win = tk.Toplevel(self.top)
        win.title("区間対照 | " + self.rows.item(nid, "values")[2])
        names = tk.Listbox(win, width=108, height=11)
        names.pack(fill="x")
        for row in rows:
            label = (
                "要確認"
                if row["id"] in flags
                else "用語候補"
                if row["slot"] in term_slots
                else ""
            )
            names.insert("end", f"{label} {row['id']}  {row['text'][:56]}")
        boxes = []
        for label in ("原文", "日本語整理版", "English", "検証指摘"):
            ttk.Label(win, text=label).pack(anchor="w")
            box = tk.Text(win, width=108, height=3, wrap="word")
            box.pack(fill="both")
            boxes.append(box)

        def show(event=None):
            if not names.curselection():
                return
            row = rows[names.curselection()[0]]
            sid = row["id"]
            v = state["values"].get(sid, {})
            for i, (box, txt) in enumerate(
                zip(
                    boxes,
                    (
                        row["text"],
                        v.get("ja", ""),
                        v.get("en", ""),
                        "\n".join(flags.get(sid, [])),
                    ),
                )
            ):
                box.config(state="normal")
                box.delete("1.0", "end")
                box.insert("1.0", txt)
                if i in (0, 3) or i == 1 and structure["genre"] in {"poetry", "lyrics"}:
                    box.config(state="disabled")

        def save():
            if not names.curselection():
                return
            row = rows[names.curselection()[0]]
            sid = row["id"]
            try:
                with common.import_lock():
                    if (
                        common.read_json(cp) != state
                        or editions.article(nid)["source_hash"] != state["source_hash"]
                    ):
                        raise ValueError("データが更新されました。開き直してください")
                    pair = dict(
                        ja=boxes[1].get("1.0", "end-1c"),
                        en=boxes[2].get("1.0", "end-1c"),
                    )
                    if row["text"].strip() and not all(
                        t.strip() for t in pair.values()
                    ):
                        raise ValueError("空の区間です")
                    previous = state["values"].get(sid)
                    if pair != previous:
                        state.setdefault("manual_history", {}).setdefault(
                            sid, []
                        ).append(
                            dict(
                                before=previous,
                                after=pair,
                                source_hash=state["source_hash"],
                                at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            )
                        )
                    state["values"][sid] = pair
                    state.setdefault("manual", {})[sid] = editions.digest(pair)
                    state["attempts"][sid] = 2
                    editions.atomic(cp, state)
                    editions.atomic(
                        rp,
                        dict(
                            report,
                            status="held",
                            issues=[
                                dict(
                                    id=sid,
                                    lang="ja/en",
                                    code="manual_edit",
                                    detail="再検証待ち",
                                )
                            ],
                        ),
                    )
                self.message(sid + " を保存しました。機械検証で再照合してください")
                self.refresh()
            except (ValueError, SystemExit) as e:
                self.message(str(e))

        def decide():
            if not names.curselection():
                return
            sid = rows[names.curselection()[0]]["id"]
            allowed = {
                "semantic_edit",
                "strength",
                "term",
                "context",
                "quotation",
                "subject_predicate",
                "name",
                "negation",
                "line_drift",
                "omission",
                "addition",
                "peer_context",
                "independent_semantics",
                "independent_evidence",
            }
            pending = [
                i
                for i in report.get("issues", [])
                if i.get("id") == sid and i["code"] in allowed
            ]
            if not pending:
                return self.message("この区間に個別判断できる指摘はありません")
            for i in pending:
                reason = simpledialog.askstring(
                    "Ownerの個別確認",
                    i["code"]
                    + " "
                    + i.get("detail", "")
                    + "\n原文と照合し、現在の表現を採用する理由",
                    parent=win,
                )
                if not reason or not reason.strip():
                    continue
                try:
                    with common.import_lock():
                        if (
                            common.read_json(cp) != state
                            or editions.article(nid)["source_hash"]
                            != state["source_hash"]
                        ):
                            raise ValueError(
                                "データが更新されました。開き直してください"
                            )
                        key = editions.digest(
                            [
                                state["source_hash"],
                                sid,
                                i["lang"],
                                i["code"],
                                i["detail"],
                                state["values"][sid],
                            ]
                        )
                        state.setdefault("decisions", {})[key] = {
                            "id": sid,
                            "reason": reason.strip(),
                            "by": "owner",
                        }
                        editions.atomic(cp, state)
                except (ValueError, SystemExit) as e:
                    return self.message(str(e))
            self.message("区間判断を保存しました。機械検証で記事全体を照合してください")

        names.bind("<<ListboxSelect>>", show)
        initial = next(
            (index for index, row in enumerate(rows) if row["id"] == focus), 0
        )
        names.selection_set(initial)
        names.see(initial)
        show()
        ttk.Button(win, text="修正を保存", command=save).pack()
        ttk.Button(win, text="この指摘をOwnerとして確認", command=decide).pack()

    def metadata(self):
        try:
            r, p, d = self.one()
        except ValueError as e:
            self.message(str(e))
            return
        win = tk.Toplevel(self.top)
        win.title("要旨・根拠区間・確認事項・訳注")
        box = tk.Text(win, width=100, height=32, wrap="word")
        box.pack(fill="both", expand=True)
        box.insert(
            "1.0",
            json.dumps(
                {"metadata": d["metadata"], "notes": d["notes"]},
                ensure_ascii=False,
                indent=2,
            ),
        )

        def save():
            try:
                with common.import_lock():
                    if (
                        common.read_json(p) != d
                        or editions.article(r["id"])["source_hash"] != d["source_hash"]
                    ):
                        raise ValueError("データが変更されました。開き直してください")
                    raw = json.loads(box.get("1.0", "end-1c"))
                    if not isinstance(raw["notes"], list) or any(
                        not isinstance(v, str) for v in raw["notes"]
                    ):
                        raise ValueError("訳注は文字列の配列で入力してください")
                    new = dict(
                        d,
                        metadata=raw["metadata"],
                        notes=raw["notes"],
                        review="machine",
                    )
                    new["issues"] = editions.checks(r, new)
                    cp = pipeline.files(r["id"])[1]
                    state = common.read_json(cp)
                    if not state or state["source_hash"] != r["source_hash"]:
                        raise ValueError(
                            "差分生成で現在のチェックポイントを準備してください"
                        )
                    if not messagebox.askyesno(
                        "根拠確認",
                        "原文と日英の要旨・指摘・訳注を照合し、この変更を保存しますか？",
                        parent=win,
                    ):
                        return
                    state.update(
                        metadata_override=new["metadata"], notes_override=new["notes"]
                    )
                    editions.atomic(cp, state)
                    self.message(
                        "編集内容を保存しました。機械検証で公開候補を更新してください"
                    )
                self.refresh()
                win.destroy()
            except (ValueError, KeyError, TypeError, SystemExit) as e:
                messagebox.showerror("保存", str(e), parent=win)

        ttk.Button(win, text="変更を保存", command=save).pack()

    def terms(self):
        try:
            ids = self.rows.selection()
            if len(ids) != 1:
                raise ValueError("1記事を選択してください")
            r = editions.article(ids[0])
            ip, cp, _ = pipeline.files(r["id"])
            structure = common.read_json(ip)
            state = common.read_json(cp, {})
            if not structure or state.get("source_hash") != r["source_hash"]:
                raise ValueError("現在の原文の処理結果がありません")
            from edition_segments import assemble

            d = dict(
                source_hash=r["source_hash"],
                en=assemble(structure, state["values"], "en"),
            )
        except ValueError as e:
            self.message(str(e))
            return
        candidates = editions.term_candidates(r, d["en"])
        if not candidates:
            self.message("この本文には明示的な定義表現の候補がありません")
            return
        win = tk.Toplevel(self.top)
        win.title("用語候補・根拠区間")
        rows = tk.Listbox(win, width=105, height=14)
        rows.pack()
        for t in candidates:
            rows.insert("end", t["ja"] + "  |  " + " ".join(t["ja_evidence"]))

        def adopt():
            if not rows.curselection():
                return
            t = candidates[rows.curselection()[0]]
            term = simpledialog.askstring("共通辞典", "確認した英語表記", parent=win)
            if not term or not term.strip():
                return
            meaning = simpledialog.askstring(
                "共通辞典", "この箇所に基づく英語定義", parent=win
            )
            if not meaning:
                return
            unique = messagebox.askyesno(
                "用語の区分", "著者の独自概念として登録しますか？", parent=win
            )
            if not messagebox.askyesno(
                "Owner確認",
                "確認済みの訳語と定義を今後の翻訳の共通辞典に登録しますか？",
                parent=win,
            ):
                return
            try:
                with common.import_lock():
                    if editions.article(r["id"])["source_hash"] != d["source_hash"]:
                        raise ValueError("原文が更新されています")
                    path = common.CONTENT / "edition-glossary.json"
                    data = common.read_json(path, {})
                    tax = common.read_json(common.META / "taxonomy.json")["concepts"]
                    match = next((c["id"] for c in tax if c["ja"] == t["ja"]), None)
                    key = next(
                        (k for k, v in data.items() if v["ja"] == t["ja"]),
                        match or "term-" + editions.digest(t["ja"])[:12],
                    )
                    previous = data.get(key, {})
                    changes = previous.get("changes", [])
                    if previous.get("definition"):
                        changes = [*changes, previous["definition"]]
                    data[key] = dict(
                        ja=t["ja"],
                        en=term.strip(),
                        aliases=[t["ja"]],
                        kind="Jinn concept" if unique else "existing term",
                        policy="Use the owner-reviewed equivalent in this context.",
                        owner_confirmed=True,
                        changes=changes,
                        definition=dict(
                            ja=" ".join(t["ja_evidence"]),
                            en=meaning,
                            source=r["id"],
                            source_hash=d["source_hash"],
                            slot=t["slots"][0],
                        ),
                    )
                    editions.atomic(path, data)
                win.destroy()
            except (SystemExit, ValueError) as e:
                self.message(str(e))

        ttk.Button(win, text="選択語を確認・登録", command=adopt).pack()

    def review(self, kind):
        try:
            with common.import_lock():
                r, p, d = self.one()
                if not publishable(r, d):
                    raise ValueError("合格した版を選択してください")
                issues = editions.checks(r, d)
                if kind == "owner" and d["review"] != "quality":
                    raise ValueError("品質確認を先に記録してください")
                if messagebox.askyesno(
                    "確認記録",
                    f"{r['title']}\n原文、要旨、訳文、検証指摘{len(issues)}件を確認して {kind} と記録しますか？",
                    parent=self.top,
                ):
                    d.update(issues=issues, review=kind)
                    d["quality_gate"]["editorial_reviewer"] = "GUI"
                    editions.atomic(p, d)
                    self.message(f"{r['id']} review={kind}")
                    self.refresh()
        except (SystemExit, ValueError) as e:
            self.message(str(e))

    def policy(self):
        data = common.read_json(editions.POLICY)
        win = tk.Toplevel(self.top)
        win.title("モデル・共通プロンプト")
        calibration = common.read_json(common.META / "direct-validation.json", {})
        ttk.Label(
            win, text=f"原文直訳　{direct.MODEL}　　独立検証　{direct.REVIEWER}"
        ).pack()
        ttk.Label(
            win,
            text=f"重大な問題の検出　{calibration.get('detected', '–')}/{calibration.get('defects', '–')}　　自動配信　{'有効' if direct.qualified() else '個別照合が必要'}",
        ).pack()
        ttk.Label(win, text="日本語推敲・旧方式の生成モデル").pack()
        model = ttk.Entry(win, width=60)
        model.pack()
        model.insert(0, data["model"])
        ttk.Label(win, text="区間・記事全体の意味検証モデル").pack()
        reviewer = ttk.Entry(win, width=60)
        reviewer.pack()
        reviewer.insert(0, data.get("validation_model", data["model"]))
        ttk.Label(win, text="根拠が曖昧な指摘の独立照合モデル").pack()
        peer = ttk.Entry(win, width=60)
        peer.pack()
        peer.insert(0, data.get("peer_model", ""))
        box = tk.Text(win, width=90, height=12, wrap="word")
        box.pack()
        box.insert("1.0", data["instruction"])

        def save():
            name = model.get().strip()
            instruction = box.get("1.0", "end-1c").strip()
            if not name or not instruction:
                return
            try:
                with common.import_lock():
                    data.update(
                        model=name,
                        validation_model=reviewer.get().strip() or name,
                        peer_model=peer.get().strip(),
                        instruction=instruction,
                    )
                    editions.atomic(editions.POLICY, data)
                win.destroy()
            except SystemExit as e:
                self.message(str(e))

        ttk.Button(win, text="保存", command=save).pack()

    def run_helper(self, args, stop_file=None):
        with subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc:
            while True:
                try:
                    output, _ = proc.communicate(timeout=0.5)
                    if proc.returncode:
                        raise RuntimeError(output[-1500:] or f"exit {proc.returncode}")
                    return output.strip()
                except subprocess.TimeoutExpired:
                    if self.stop.is_set():
                        if stop_file is not None:
                            if not stop_file.exists():
                                stop_file.touch()
                            continue
                        proc.terminate()
                        proc.communicate()
                        raise InterruptedError(
                            "中断しました。保存済みキャッシュを次回再利用します"
                        )

    def relate(self):
        ids = list(self.rows.selection())
        if len(ids) < 2:
            return

        def go():
            ensure_ollama()
            python = os.environ.get(
                "JINN_EMBED_PYTHON",
                "D:/AI/JinnHarness/backend/.venv/Scripts/python.exe",
            )
            args = [
                python,
                str(common.ARCHIVE / "tools" / "edition_relations.py"),
                *ids,
            ]
            return self.run_helper(args)

        self.submit(go)

    def build(self):
        from manage_import import build

        def go():
            with common.import_lock():
                build(shutil.which("node") or "node")
            return "静的サイトを生成しました"

        self.submit(go)

    def extracts(self):
        ids = list(self.rows.selection())
        if not ids:
            return
        python = os.environ.get(
            "JINN_EMBED_PYTHON", "D:/AI/JinnHarness/backend/.venv/Scripts/python.exe"
        )

        def refresh():
            args = [python, str(common.ARCHIVE / "tools" / "edition_tracks.py"), *ids]
            return self.run_helper(args)

        self.submit(refresh)

    def close(self):
        if self.future and not self.future.done():
            self.stop.set()
            self.message("実行中の区間が終了してから閉じてください")
            return
        self.pool.shutdown()
        self.top.destroy()
