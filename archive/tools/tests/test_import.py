"""Importer tests on a synthetic export. Run: python -m unittest discover -s archive/tools/tests"""
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import common  # noqa: E402
import note_import  # noqa: E402
import wxr  # noqa: E402
from sanitize import sanitize  # noqa: E402

HEAD = ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/" '
        'xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:wp="http://wordpress.org/export/1.2/"><channel><title>t</title><link>https://note.com/x</link><pubDate>Mon, 01 Jan 2026 00:00:00 +0900</pubDate>')


def item(note_id, title, body, status="publish", date="2026-01-02 10:00:00", password=""):
    return (f"<item><title><![CDATA[{title}]]></title><link>https://note.com/x/n/{note_id}</link><guid isPermaLink=\"false\">{note_id}</guid>"
            f"<content:encoded><![CDATA[{body}]]></content:encoded><wp:post_date>{date}</wp:post_date><wp:post_date_gmt>{date}</wp:post_date_gmt>"
            f"<wp:post_modified>{date}</wp:post_modified><wp:post_modified_gmt>{date}</wp:post_modified_gmt><wp:status>{status}</wp:status>"
            f"<wp:post_type>post</wp:post_type><wp:post_password>{password}</wp:post_password></item>")


class ImporterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.imports = root / "imports"
        self.imports.mkdir()
        self.saved = {k: getattr(common, k) for k in ("REPO", "CONTENT", "ARTICLES", "OUT", "MEDIA")}
        common.REPO = root
        common.CONTENT = root / "content"
        common.ARTICLES = common.CONTENT / "articles"
        common.OUT = root / "out"
        common.MEDIA = common.OUT / "media"

    def tearDown(self):
        for key, value in self.saved.items():
            setattr(common, key, value)
        self.tmp.cleanup()

    def export(self, name, items, assets=("naaaaaa1_a.png", "nddddddd4_d.png")):
        path = self.imports / name
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("note-x-1.xml", HEAD + "".join(items) + "</channel></rss>")
            for asset in assets:
                archive.writestr("assets/" + asset, b"PNG" + asset.encode())
        return path

    def run_import(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = note_import.main([*args, "--imports-dir", str(self.imports), "--no-verify", "--no-build"])
        return code, out.getvalue()

    def published(self):
        return sorted(p.stem for p in common.ARTICLES.glob("*.json")) if common.ARTICLES.exists() else []

    def base(self):
        return [
            item("naaaaaa1", "公開記事", '<p name="x" id="x">本文<img src="/assets/naaaaaa1_a.png"></p><script>alert(1)</script>'),
            item("nbbbbbb2", "二つ目", "<h2>見出し</h2><p>テキスト</p>"),
            item("nccccccc3", "下書きの秘密", "<p>SECRET-DRAFT-BODY</p>", status="draft"),
            item("nddddddd4", "鍵付き", '<p>LOCKED<img src="/assets/nddddddd4_d.png"></p>', password="pw"),
        ]

    def test_quarantine_is_the_default(self):
        self.export("a.zip", self.base())
        code, out = self.run_import("apply")
        self.assertEqual(code, 0)
        self.assertEqual(self.published(), [])
        self.assertIn("quarantined for access review 3", out)

    def test_public_private_split_and_no_draft_leak(self):
        zip_path = self.export("a.zip", self.base())
        before = common.sha256_file(zip_path)
        code, _ = self.run_import("apply", "--assume-public")
        self.assertEqual(code, 0)
        self.assertEqual(self.published(), ["naaaaaa1", "nbbbbbb2"])
        self.assertEqual(common.sha256_file(zip_path), before, "the ZIP must not be modified")
        public = "".join(p.read_text(encoding="utf-8") for root in (common.CONTENT, common.OUT) for p in root.rglob("*") if p.is_file() and p.suffix in (".json", ".html"))
        for secret in ("SECRET-DRAFT-BODY", "下書きの秘密", "nccccccc3", "LOCKED", "nddddddd4", "alert(1)"):
            self.assertNotIn(secret, public)
        self.assertEqual(sorted(p.name for p in common.MEDIA.iterdir()), ["naaaaaa1_a.png"], "only images of public articles are copied")
        private = self.imports / common.config()["private_dir_name"]
        self.assertTrue((private / "drafts" / "nccccccc3.json").exists())
        self.assertTrue((private / "quarantine" / "nddddddd4.json").exists())

    def test_dry_run_changes_nothing(self):
        self.export("a.zip", self.base())
        code, out = self.run_import("preview", "--assume-public")
        self.assertEqual(code, 0)
        self.assertIn("New: 2", out)
        self.assertFalse(common.CONTENT.exists() or common.OUT.exists())

    def test_differential_import_and_rollback(self):
        self.export("a.zip", self.base())
        self.run_import("apply", "--assume-public")
        first = json.loads((common.ARTICLES / "nbbbbbb2.json").read_text(encoding="utf-8"))
        items = self.base()
        items[1] = item("nbbbbbb2", "二つ目", "<h2>見出し</h2><p>テキスト改訂</p>")
        items.append(item("neeeeeee5", "新規", "<p>new</p>"))
        second = self.export("b.zip", items)
        code, out = self.run_import("apply", "--assume-public", "--zip", str(second))
        self.assertEqual(code, 0)
        for expected in ("New: 1", "Updated (content hash changed): 1", "Unchanged: 1"):
            self.assertIn(expected, out)
        self.assertEqual(self.published(), ["naaaaaa1", "nbbbbbb2", "neeeeeee5"])
        code, _ = self.run_import("rollback")
        self.assertEqual(code, 0)
        self.assertEqual(self.published(), ["naaaaaa1", "nbbbbbb2"])
        self.assertEqual(json.loads((common.ARTICLES / "nbbbbbb2.json").read_text(encoding="utf-8")), first)

    def test_missing_article_is_kept_and_reported(self):
        self.export("a.zip", self.base())
        self.run_import("apply", "--assume-public")
        second = self.export("b.zip", self.base()[1:])
        code, out = self.run_import("apply", "--assume-public", "--zip", str(second))
        self.assertEqual(code, 0)
        self.assertIn("Missing from this export (kept unless --on-missing remove): 1", out)
        self.assertEqual(self.published(), ["naaaaaa1", "nbbbbbb2"])
        self.assertTrue((common.MEDIA / "naaaaaa1_a.png").exists())

    def test_delta_keeps_working_history_and_snapshots_changed_editions(self):
        self.export("a.zip", self.base())
        self.assertEqual(self.run_import("apply", "--assume-public")[0], 0)
        workspace = common.REPO / "_archive_private" / "edition-work"
        files = []
        for nid in ("naaaaaa1", "nbbbbbb2"):
            for root in (workspace / "direct", workspace / "abstracts",
                         common.CONTENT / "direct-english" / "published", common.CONTENT / "copyedits"):
                f = root / (nid + ".json")
                common.write_json(f, {"id": nid, "history": ["translated", "fixed"]})
                files.append((f, f.read_bytes()))
        items = self.base()
        items[1] = item("nbbbbbb2", "二つ目", "<p>改訂</p>")
        items.append(item("neeeeeee5", "新規", "<p>new</p>"))
        z = self.export("b.zip", items)
        code, report = self.run_import("apply", "--assume-public", "--zip", str(z))
        self.assertEqual(code, 0)
        for text in ("New: 1", "Updated (content hash changed): 1", "Unchanged: 1"):
            self.assertIn(text, report)
        for f, saved in files:
            self.assertEqual(f.read_bytes(), saved)
        snapshots = common.private_dir(self.imports) / "snapshots"
        for stream in ("direct", "abstracts"):
            backup, = snapshots.glob("*/edition-work/" + stream + "/nbbbbbb2.json")
            self.assertEqual(backup.read_bytes(), (workspace / stream / backup.name).read_bytes())

    def test_status_change_needs_a_decision(self):
        self.export("a.zip", self.base())
        self.run_import("apply", "--assume-public")
        items = self.base()
        items[0] = item("naaaaaa1", "公開記事", "<p>本文</p>", status="draft")
        second = self.export("b.zip", items)
        code, _ = self.run_import("apply", "--assume-public", "--zip", str(second))
        self.assertEqual(code, 2, "apply must stop and ask")
        self.assertEqual(self.published(), ["naaaaaa1", "nbbbbbb2"])
        code, _ = self.run_import("apply", "--assume-public", "--zip", str(second), "--on-unpublished", "withdraw")
        self.assertEqual(code, 0)
        self.assertEqual(self.published(), ["nbbbbbb2"])
        self.assertFalse((common.MEDIA / "naaaaaa1_a.png").exists())

    def test_owner_review_overrides(self):
        self.export("a.zip", self.base())
        self.run_import("review", "approve", "naaaaaa1")
        self.run_import("apply")
        self.assertEqual(self.published(), ["naaaaaa1"])

    def test_duplicate_ids_are_collapsed(self):
        items = self.base() + [item("naaaaaa1", "公開記事 新", "<p>later</p>", date="2026-02-01 00:00:00")]
        self.export("a.zip", items)
        _, out = self.run_import("apply", "--assume-public")
        self.assertIn("unique IDs 4, duplicate IDs 1", out)
        self.assertEqual(json.loads((common.ARTICLES / "naaaaaa1.json").read_text(encoding="utf-8"))["title"], "公開記事 新")

    def test_cached_access_is_scoped_to_the_reviewed_export(self):
        item = {"id": "naaaaaa1", "post_password": "", "source_hash": "same", "zip_sha256": "next"}
        cached = {"naaaaaa1": {"result": "public", "source_hash": "same", "zip_sha256": "previous"}}
        self.assertFalse(note_import.decide_access(item, {}, cached, False)[0])
        cached["naaaaaa1"]["zip_sha256"] = "next"
        self.assertTrue(note_import.decide_access(item, {}, cached, False)[0])
        cached["naaaaaa1"]["result"] = "restricted"
        self.assertFalse(note_import.decide_access(item, {"naaaaaa1": "approved"}, cached, True)[0])

    def test_incomplete_access_response_stays_private(self):
        data = {"status": "published", "price": 0, "can_read": True}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps({"data": data}).encode())):
            self.assertEqual(note_import.verify_on_note("naaaaaa1")["result"], "unknown")

    def test_owner_selection_is_limited_to_current_input(self):
        # Exercise the same planning path used by the offline GUI.
        path = self.export("a.zip", self.base())
        private = common.private_dir(self.imports)
        export = note_import.load_export(path, private)
        choices = {"naaaaaa1": "approved", "nbbbbbb2": "hold"}
        plan = note_import.build_plan(export, private, False, False, "withdraw", "remove", choices)
        self.assertEqual([i["id"] for i in plan["public"]], ["naaaaaa1"])
        self.assertFalse((private / "review.json").exists())
        other = note_import.build_plan(export, private, False, False, "withdraw", "remove")
        self.assertFalse(other["public"])

    def test_zip_slip_is_refused(self):
        path = self.imports / "evil.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("../escape.txt", "x")
        with self.assertRaises(wxr.ExportError):
            wxr.safe_extract(path, self.imports / "target")


class SanitizerTest(unittest.TestCase):
    def test_active_content_is_removed_and_text_kept(self):
        result = sanitize('<p onclick="x()" style="color:red">文<a href="javascript:alert(1)">リンク</a><iframe src="https://example.com/e"></iframe></p><svg><script>1</script></svg><img src="data:image/png;base64,AA">')
        self.assertNotRegex(result["html"], r"onclick|style=|javascript:|<iframe|<svg|<script|data:")
        self.assertIn("文", result["text"])
        self.assertIn("リンク", result["text"])
        self.assertTrue(result["text_preserved"])
        self.assertEqual(result["embeds"], ["https://example.com/e"])


if __name__ == "__main__":
    unittest.main()
