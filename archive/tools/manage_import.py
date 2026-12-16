"""Local, offline Owner review of a complete note export. Start with python manage_import.py."""
from __future__ import annotations

import concurrent.futures
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import common
import note_import
import wxr


def check_storage(path):
    if path.is_relative_to(common.REPO / "imports"):
        # Existing Windows checkouts may already keep the ZIP in the ignored imports folder.
        git = shutil.which("git")
        if git:
            ignored = subprocess.run([git, "check-ignore", "-q", "--", "imports/"], cwd=common.REPO)
            tracked = subprocess.check_output([git, "ls-files", "--", "imports/"], cwd=common.REPO)
            if ignored.returncode == 0 and not tracked:
                return
    if path.is_relative_to(common.REPO) or any(
        (p / ".git").is_file() or (p / ".git" / "HEAD").is_file() for p in (path, *path.parents)
    ):
        raise ValueError("原本と作業データはGit管理外に置いてください。除外済みの imports フォルダーも使えます。")


def read_candidates(path):
    path = path.resolve(strict=True)
    check_storage(path)
    private = common.private_dir(path.parent)
    check_storage(private.resolve())
    private.mkdir(parents=True, exist_ok=True, mode=0o700)
    export = note_import.load_export(path, private)
    # This first plan is only an inventory. Nothing here authorizes publication.
    inventory = note_import.build_plan(export, private, True, False, "withdraw", "remove")
    return private, export, inventory


def reviewed_plan(path, expected_sha, selected):
    private, export, inventory = read_candidates(path)
    eligible = {item["id"] for item in inventory["public"]}
    if export["zip_sha256"] != expected_sha or not selected <= eligible:
        raise ValueError("ZIPまたは公開条件が変わりました。ZIPを選び直してください。")
    choices = {key: ("approved" if key in selected else "hold") for key in eligible}
    plan = note_import.build_plan(export, private, False, False, "withdraw", "remove", choices)
    return private, plan


def signature(plan):
    # Bind confirmation to the exact source, previous public state, removals and media.
    keys = ("manifest", "summary", "file_hash", "new", "updated", "unchanged", "remove",
            "media_add", "media_update", "media_remove", "problems")
    data = {key: plan[key] for key in keys}
    data["public"] = sorted(i["id"] for i in plan["public"])
    return common.sha256_bytes(json.dumps(data, sort_keys=True).encode())


def preview(path, expected_sha, selected):
    with common.import_lock():
        private, plan = reviewed_plan(path, expected_sha, selected)
        report = note_import.write_private_records(plan, private, note_import.now_stamp(), "preview")
        return plan, signature(plan), report


def blocks_import(plan):
    invalid = {"text_changed_by_sanitizer", "missing_image", "missing_date"}
    return bool(plan["blocking"]) or any(p["kind"] in invalid for p in plan["problems"])


def check_privacy(plan):
    allowed = {i["id"] for i in plan["public"]} | set(plan.get("managed", []))
    published = common.read_json(common.CONTENT / "manifest.json")["articles"]
    if set(published) != allowed:
        raise ValueError("選択した公開対象と生成結果が一致しません。")
    for name, digest in plan["file_hash"].items():
        if common.sha256_file(common.MEDIA / name) != digest:
            raise ValueError("取り込んだ画像の内容がZIPと一致しません。")
    blocked = {i["id"] for i in plan["items"] if wxr.ID_PATTERN.fullmatch(i["id"])} - allowed
    removed = {key.encode() for key in plan["remove"]}
    if not blocked and not removed:
        return
    pattern = re.compile(rb"(?<![0-9a-z])n[0-9a-f]{6,20}(?![0-9a-z])")
    forbidden = {key.encode() for key in blocked}
    for directory in (common.CONTENT, common.META, common.REPO / "docs"):
        for file in directory.rglob("*"):
            if not file.is_file():
                continue
            found = pattern.findall(file.name.encode())
            if file.suffix.lower() in {".html", ".json", ".xml", ".txt", ".js", ".css", ".md"}:
                found.extend(pattern.findall(file.read_bytes()))
            archive_output = directory != common.REPO / "docs" or file.is_relative_to(common.OUT) or file == directory / "sitemap.xml"
            if not forbidden.isdisjoint(found) or (archive_output and not removed.isdisjoint(found)):
                raise ValueError(f"公開対象から外した記事への参照が残っています。{file.relative_to(common.REPO)}")


def build(node):
    note_import.rebuild()
    subprocess.run([node, "docs/tools/generate-index-ja.mjs"], cwd=common.REPO, check=True)


def import_reviewed(path, expected_sha, selected, confirmed):
    node = shutil.which("node")
    if not node:
        raise ValueError("サイト生成にはNode.js 22以降が必要です。")
    with common.import_lock():
        private, plan = reviewed_plan(path, expected_sha, selected)
        if signature(plan) != confirmed:
            raise ValueError("確認後にデータが変わりました。もう一度差分を確認してください。")
        if blocks_import(plan):
            raise ValueError("ZIPに要確認項目があります。差分レポートを確認してください。")
        stamp = note_import.now_stamp()
        while (private / "snapshots" / stamp).exists():
            stamp += "x"
        report = note_import.write_private_records(plan, private, stamp, "apply")
        try:
            note_import.apply(plan, private, stamp)
            build(node)
            check_privacy(plan)
            tests = sorted(str(p) for p in (common.REPO / "tests").glob("*.mjs"))
            with report.with_suffix(".test.log").open("wb") as log:
                subprocess.run([node, "--test", *tests], cwd=common.REPO, stdout=log,
                               stderr=subprocess.STDOUT, check=True)
        except (Exception, SystemExit) as error:
            if (private / "snapshots" / stamp / "meta.json").is_file():
                note_import.rollback(private, stamp)
                build(node)
            raise RuntimeError(f"取込に失敗しました。詳細は {report.parent} にあります。\n{error}") from error
        return report


class Manager:
    def __init__(self, root):
        self.root = root
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.path = self.confirmed = None
        self.selected = set()
        self.eligible = set()
        self.busy = False
        root.title("Knowledge Archive | ZIP取り込み")
        root.geometry("1100x700")
        root.protocol("WM_DELETE_WINDOW", self.close)
        box = ttk.Frame(root, padding=14)
        box.pack(fill="both", expand=True)
        self.name = tk.StringVar(value="noteの完全エクスポートZIPを選んでください。")
        ttk.Label(box, textvariable=self.name, wraplength=900).pack(anchor="w")
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=8)
        from edition_gui import EditionManager
        ttk.Button(bar, text="原文整理・英訳管理", command=lambda: EditionManager(root)).pack(side="right")
        from author_gui import AuthorWindow
        ttk.Button(bar, text="直接登録・下書き・版管理", command=lambda: AuthorWindow(root)).pack(side="right", padx=5)
        self.choose = ttk.Button(bar, text="ZIPを選ぶ", command=self.pick)
        self.choose.pack(side="left")
        self.on = ttk.Button(bar, text="選択行を公開対象にする", command=lambda: self.mark(True))
        self.off = ttk.Button(bar, text="選択行を除外", command=lambda: self.mark(False))
        self.all = ttk.Button(bar, text="候補をすべて選択", command=self.select_candidates)
        for button in (self.all, self.on, self.off):
            button.pack(side="left", padx=3)
        ttk.Label(box, text="無料で一般公開中で、本文・画像の転載権限を確認できた記事を選んでください。複数行を選択できます。").pack(anchor="w")
        table = ttk.Frame(box)
        table.pack(fill="both", expand=True, pady=6)
        self.rows = ttk.Treeview(table, columns=("access", "change", "title", "id"), show="headings")
        for key, label, width in (("access", "掲載", 90), ("change", "差分・状態", 140),
                                  ("title", "記事名", 430), ("id", "note ID", 145)):
            self.rows.heading(key, text=label)
            self.rows.column(key, width=width, stretch=key == "title")
        scroll = ttk.Scrollbar(table, command=self.rows.yview)
        self.rows.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.rows.pack(fill="both", expand=True)
        self.status = tk.StringVar()
        ttk.Label(box, textvariable=self.status, wraplength=900).pack(anchor="w", pady=6)
        controls = ttk.Frame(box)
        controls.pack(fill="x")
        self.preview = ttk.Button(controls, text="差分と公開件数を確認", command=self.inspect)
        self.apply = ttk.Button(controls, text="インポート・生成・検証", command=self.run)
        self.preview.pack(side="left")
        self.apply.pack(side="right")
        self.enable()

    def enable(self):
        for button in (self.choose, self.all, self.on, self.off, self.preview, self.apply):
            active = not self.busy and (button == self.choose or self.path is not None)
            if button == self.apply:
                active = active and self.confirmed is not None
            button.state(["!disabled" if active else "disabled"])

    def work(self, message, operation, done):
        self.busy = True
        self.status.set(message)
        self.enable()
        future = self.pool.submit(operation)

        def poll():
            if not future.done():
                self.root.after(120, poll)
                return
            self.busy = False
            try:
                done(future.result())
            except (Exception, SystemExit) as error:
                self.confirmed = None
                self.status.set(str(error))
                messagebox.showerror("処理を完了できませんでした", str(error), parent=self.root)
            self.enable()
        self.root.after(120, poll)

    def pick(self):
        picked = filedialog.askopenfilename(initialdir=common.imports_dir(), filetypes=[("note ZIP", "*.zip")])
        if not picked:
            return
        path = pathlib.Path(picked)
        self.path = self.confirmed = None
        self.rows.delete(*self.rows.get_children())
        self.selected.clear()
        self.eligible.clear()
        self.name.set(str(path))

        def load():
            with common.import_lock():
                return read_candidates(path)[2]

        def show(plan):
            self.path, self.sha = path, plan["summary"]["zip_sha256"]
            new, updated = set(plan["new"]), set(plan["updated"])
            self.eligible = {i["id"] for i in plan["public"]}
            for i in plan["public"]:
                key = i["id"]
                change = "追加" if key in new else "更新" if key in updated else "既存"
                self.rows.insert("", "end", iid=key, values=("除外", change, i["title"], key))
            for i in plan["quarantined"] + plan["private_items"]:
                self.rows.insert("", "end", values=("対象外", i.get("access_basis", i["status"]), i["title"], i["id"]))
            for key in plan["missing"]:
                self.rows.insert("", "end", values=("取り下げ", "ZIPに不在", "", key))
            s = plan["summary"]
            counts = s["status_counts"]
            published, drafts = counts.get("publish", 0), counts.get("draft", 0)
            other = s["items_in_xml"] - published - drafts
            self.status.set(f"原本 {s['items_in_xml']}件（公開 {published}・下書き {drafts}・その他 {other}）　掲載候補 {len(self.eligible)}件")
        self.work("ZIPを読み込み中…", load, show)

    def select_candidates(self):
        self.rows.selection_set(sorted(self.eligible))

    def mark(self, include):
        for key in self.eligible.intersection(self.rows.selection()):
            if include:
                self.selected.add(key)
            else:
                self.selected.discard(key)
            self.rows.set(key, "access", "公開" if include else "除外")
        self.confirmed = None
        self.status.set(f"公開対象 {len(self.selected)} 件")
        self.enable()

    def inspect(self):
        def show(result):
            plan, token, report = result
            s = plan["summary"]
            self.confirmed = None if blocks_import(plan) else token
            self.summary = (f"公開 {s['public']}件（追加 {s['new']}・更新 {s['updated']}・変更なし {s['unchanged']}）\n"
                            f"現在の掲載記事から取り下げ {s['to_remove']}件　画像 追加 {s['media_add']}・更新 {s['media_update']}・削除 {s['media_remove']}\n"
                            f"確認事項 {s['problems']}件・重複ID {s['duplicate_ids']}件")
            state = "取り込み前に修正が必要です。" if self.confirmed is None else ""
            self.status.set(self.summary + f"\n{state} 詳細レポート　{report}")
        self.work("差分を計算中…", lambda: preview(self.path, self.sha, self.selected), show)

    def run(self):
        if not messagebox.askyesno("公開対象を確定", self.summary + "\nこの内容でローカルサイトを更新しますか？", parent=self.root):
            return
        token, self.confirmed = self.confirmed, None
        def done(report):
            self.path = None
            self.status.set(f"インポート・サイト生成・検証が完了しました。\n{report}")
        self.work("インポート・サイト生成・検証中…", lambda: import_reviewed(self.path, self.sha, self.selected, token), done)

    def close(self):
        if self.busy:
            messagebox.showinfo("処理中", "処理が終了してから閉じてください。", parent=self.root)
            return
        self.pool.shutdown()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    Manager(window)
    window.mainloop()
