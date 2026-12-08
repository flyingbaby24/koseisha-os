"""Edition review in the existing Windows import manager."""

import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from urllib.request import urlopen

import common
import editions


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
            ("全件を選択", lambda: self.rows.selection_set(self.rows.get_children())),
            ("差分生成・再開", self.run),
            ("選択を再生成", lambda: self.run(True)),
            ("中断", self.stop.set),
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
        bar = ttk.Frame(self.top)
        bar.pack(fill="x")
        for label, cmd in [
            ("原文と比較・個別修正", self.compare),
            ("要旨・論点・訳注", self.metadata),
            ("用語候補・辞典", self.terms),
            ("機械検証", self.verify),
            ("指摘区間を再翻訳", self.repair),
            ("品質確認済み", lambda: self.review("quality")),
            ("Owner承認", lambda: self.review("owner")),
        ]:
            ttk.Button(bar, text=label, command=cmd).pack(side="left")
        self.log = tk.Text(self.top, height=9, wrap="word")
        self.log.pack(fill="both")
        self.refresh()

    def refresh(self):
        self.data = editions.manifest()
        for nid in self.data:
            r = common.read_json(common.ARTICLES / (nid + ".json"))
            d = common.read_json(editions.EDITIONS / (nid + ".json"))
            state = (
                "未生成"
                if not d
                else "原本変更"
                if d["source_hash"] != r["source_hash"]
                else d["review"] + f" · 指摘 {len(d['issues'])}"
            )
            values = (nid, state, r["title"])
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

    def run(self, force=False):
        ids = list(self.rows.selection())
        if not ids:
            return
        if force and not messagebox.askyesno(
            "再生成",
            "選択した派生版を置き換え、確認状態を機械検証に戻しますか？",
            parent=self.top,
        ):
            return

        def batch():
            ensure_ollama()
            with common.import_lock():
                for nid in ids:
                    if self.stop.is_set():
                        raise InterruptedError("中断しました")
                    result = editions.generate(nid, force, self.stop.is_set)
                    self.top.after(0, self.message, f"{nid} {result}")
            return "整理・翻訳・要旨・用語照合が完了しました"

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

    def compare(self):
        try:
            r, p, d = self.one()
        except ValueError as e:
            self.message(str(e))
            return
        win = tk.Toplevel(self.top)
        win.title("原文対照・編集 | " + r["title"])
        win.geometry("1080x650")
        lines = editions.segments(r)[2]
        state = {"n": 0}
        bar = ttk.Frame(win)
        bar.pack(fill="x")
        columns = ttk.Frame(win)
        columns.pack(fill="both", expand=True)
        boxes = []
        for label in ("日本語原文", "日本語整理版", "English translation"):
            frame = ttk.Frame(columns)
            frame.pack(side="left", fill="both", expand=True)
            ttk.Label(frame, text=label).pack()
            box = tk.Text(frame, width=32, wrap="word")
            box.pack(fill="both", expand=True)
            boxes.append(box)
        pos = tk.StringVar()

        def show(step):
            i = max(0, min(len(lines) - 1, state["n"] + step))
            state["n"] = i
            for box, v in zip(boxes, [lines[i], d["ja"][i], d["en"][i]]):
                box.configure(state="normal")
                box.delete("1.0", "end")
                box.insert("1.0", v)
            boxes[0].configure(state="disabled")
            if d["literary"]:
                boxes[1].configure(state="disabled")
            pos.set(f"{i + 1}/{len(lines)}")

        def save():
            i = state["n"]
            try:
                with common.import_lock():
                    if (
                        common.read_json(p) != d
                        or editions.article(r["id"])["source_hash"] != d["source_hash"]
                    ):
                        raise ValueError(
                            "保存後にデータが変更されました。比較画面を開き直してください"
                        )
                    updated = dict(
                        d, ja=list(d["ja"]), en=list(d["en"]), review="machine"
                    )
                    updated["ja"][i] = boxes[1].get("1.0", "end-1c")
                    updated["en"][i] = boxes[2].get("1.0", "end-1c")
                    updated["issues"] = editions.checks(r, updated)
                    editions.atomic(p, updated)
                    d.update(updated)
                self.refresh()
            except (ValueError, SystemExit) as e:
                messagebox.showerror("保存", str(e), parent=win)

        ttk.Button(bar, text="前", command=lambda: show(-1)).pack(side="left")
        ttk.Button(bar, text="次", command=lambda: show(1)).pack(side="left")
        ttk.Label(bar, textvariable=pos).pack(side="left")
        ttk.Button(bar, text="この区間の修正を保存", command=save).pack(side="right")
        show(0)

    def verify(self):
        ids = list(self.rows.selection())
        if not ids:
            return

        def go():
            python = os.environ.get(
                "JINN_EMBED_PYTHON",
                "D:/AI/JinnHarness/backend/.venv/Scripts/python.exe",
            )
            args = [
                python,
                str(common.ARCHIVE / "tools" / "edition_alignment.py"),
                *ids,
            ]
            self.run_helper(args)
            audit = common.read_json(editions.CACHE / "alignment.json")
            for nid in ids:
                d = common.read_json(editions.EDITIONS / (nid + ".json"))
                if not d or nid not in audit:
                    continue
                issues = editions.checks(editions.article(nid), d)
                self.top.after(
                    0,
                    self.message,
                    nid
                    + " "
                    + json.dumps([*issues, *audit[nid]["flags"]], ensure_ascii=False),
                )
            return "区間・数値・固有名詞・Embedding照合が完了しました"

        self.submit(go)

    def repair(self):
        ids = list(self.rows.selection())
        if not ids:
            return

        def run():
            ensure_ollama()
            with common.import_lock():
                for nid in ids:
                    result = editions.retranslate_flagged(nid, self.stop.is_set)
                    self.top.after(0, self.message, f"{nid} {result}")
            return "指摘区間の再翻訳が完了しました"

        self.submit(run)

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
                    editions.atomic(p, new)
                self.refresh()
                win.destroy()
            except (ValueError, KeyError, TypeError, SystemExit) as e:
                messagebox.showerror("保存", str(e), parent=win)

        ttk.Button(win, text="変更を保存", command=save).pack()

    def terms(self):
        try:
            r, p, d = self.one()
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
                issues = editions.checks(r, d)
                if kind == "owner" and d["review"] != "quality":
                    raise ValueError("品質確認を先に記録してください")
                if messagebox.askyesno(
                    "確認記録",
                    f"{r['title']}\n原文、要旨、訳文、検証指摘{len(issues)}件を確認して {kind} と記録しますか？",
                    parent=self.top,
                ):
                    d.update(issues=issues, review=kind)
                    editions.atomic(p, d)
                    self.message(f"{r['id']} review={kind}")
                    self.refresh()
        except (SystemExit, ValueError) as e:
            self.message(str(e))

    def policy(self):
        data = common.read_json(editions.POLICY)
        win = tk.Toplevel(self.top)
        win.title("モデル・共通プロンプト")
        ttk.Label(win, text="整理・英訳モデル").pack()
        model = ttk.Entry(win, width=60)
        model.pack()
        model.insert(0, data["model"])
        ttk.Label(win, text="指摘区間の再翻訳モデル").pack()
        reviewer = ttk.Entry(win, width=60)
        reviewer.pack()
        reviewer.insert(0, data.get("review_model", "qwen3.6:35b-a3b"))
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
                        review_model=reviewer.get().strip() or name,
                        instruction=instruction,
                    )
                    editions.atomic(editions.POLICY, data)
                win.destroy()
            except SystemExit as e:
                self.message(str(e))

        ttk.Button(win, text="保存", command=save).pack()

    def run_helper(self, args):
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

    def close(self):
        if self.future and not self.future.done():
            self.stop.set()
            self.message("実行中の区間が終了してから閉じてください")
            return
        self.pool.shutdown()
        self.top.destroy()
