import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import common
import edition_pages
import editions
import note_import


class EditionTests(unittest.TestCase):
    def test_unsuccessful_retranslation_preserves_saved_edition(self):
        r = dict(
            id="n123456", source_hash="hash", title="旅", html="<p>ラフテルがどこか</p>"
        )
        d = dict(
            id=r["id"],
            source_hash="hash",
            ja=["旅", "ラフテルがどこか"],
            en=["Journey", "Where is Luffy?"],
            review="machine",
            literary=False,
            metadata=dict(
                summary_ja="旅",
                summary_en="Journey",
                topic=[],
                points=[],
                conclusion=[],
                question=[],
            ),
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(editions, "EDITIONS", pathlib.Path(tmp)),
            patch.object(editions, "article", return_value=r),
            patch.object(
                editions, "infer", return_value={"translation": "ラフテルがどこか"}
            ),
        ):
            path = editions.EDITIONS / "n123456.json"
            common.write_json(path, d)
            with self.assertRaises(ValueError):
                editions.retranslate_flagged(r["id"])
            self.assertEqual(common.read_json(path), d)

    def test_only_source_markup_can_be_rendered(self):
        r = dict(
            title="題",
            html='<blockquote><p>甲<br>乙</p></blockquote><figure><img src="archive-media:a.png"><figcaption>図</figcaption></figure>',
        )
        parts, indices, words = editions.segments(r)
        self.assertEqual(words, ["題", "甲", "乙", "図"])
        out = editions.body(
            r, ["Title", "<script>bad</script>", "B", "Caption"], "../../../"
        )
        self.assertNotIn("<script>", out)
        self.assertIn(
            "<blockquote><p>&lt;script&gt;bad&lt;/script&gt;<br>B</p></blockquote>", out
        )
        self.assertIn('src="../../../media/a.png"', out)
        self.assertIn("<figcaption>Caption</figcaption>", out)
        self.assertRaises(ValueError, editions.body, r, ["missing"], "")

    def test_withdrawn_or_superseded_editions_are_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig = editions.EDITIONS
            editions.EDITIONS = pathlib.Path(tmp)
            try:
                common.write_json(
                    editions.EDITIONS / "n123456.json",
                    {"id": "n123456", "source_hash": "old"},
                )
                self.assertEqual(
                    edition_pages.load([dict(id="n123456", source_hash="new")]), {}
                )
                self.assertEqual(edition_pages.load([]), {})
            finally:
                editions.EDITIONS = orig

    def test_vault_keeps_original_if_new_zip_reuses_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            source = root / "export.zip"
            private = root / "private"
            source.write_bytes(b"first")
            h = common.sha256_file(source)
            a = note_import.preserve_original(source, h, private)
            source.write_bytes(b"second")
            b = note_import.preserve_original(
                source, common.sha256_file(source), private
            )
            self.assertEqual(a.read_bytes(), b"first")
            self.assertEqual(b.read_bytes(), b"second")
            a.write_bytes(b"tampered")
            self.assertRaises(
                ValueError, note_import.preserve_original, source, h, private
            )

    def test_names_and_poetic_lines_are_checked(self):
        r = dict(title="旅", html="<p>ラフテル<br>100年</p>")
        d = dict(
            ja=["旅", "ラフテル", "100年"],
            en=["Trip", "Luffy", "100 years"],
            literary=True,
            metadata=dict(
                summary_ja="旅",
                summary_en="Journey",
                topic=[],
                question=[],
                points=[],
                conclusion=[],
            ),
        )
        self.assertIn(["en", 1, "terminology: ラフテル"], editions.checks(r, d))
        d["ja"][1] = "別人"
        self.assertRaises(ValueError, editions.checks, r, d)
