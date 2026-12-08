import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import edition_source as source
import edition_tracks as tracks
import edition_direct as direct
import edition_pages as pages
import editions


def record(markup):
    return dict(
        id="naaaaaaa",
        source_hash="abc",
        title="見出し",
        html=markup,
        headings=[],
        links=[],
    )


class IndependentProducts(unittest.TestCase):
    def test_week_and_emphasis_have_independent_evidence(self):
        r = record("<p><strong>1週間</strong>だけ</p>")
        row = source.units(r, "short", {})[0][1]
        en = source.align(row, "⟦0⟧a week⟦2⟧ only")
        self.assertEqual(direct.accept_shape(row, en), "1 week only")
        self.assertEqual(row["inline"][0]["text"], "1週間")
        misplaced = "⟦1⟧ week ⟦0⟧only⟦2⟧"
        actual = source.inline_evidence(
            source.SourceHTML(source.restore(row, misplaced)).tokens
        )
        self.assertEqual(actual[0]["text"], "only")

    def test_relations_can_publish_without_any_english_editions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            graph = {
                "edges": [
                    dict(
                        source="a",
                        target="b",
                        source_hash="one",
                        target_hash="two",
                        source_slot=2,
                        target_slot=4,
                        type="supplements",
                        reason="Two source passages",
                        review="quality",
                    )
                ]
            }
            editions.atomic(root / "edition-relations.json", graph)
            editions.atomic(root / "data" / "atlas.json", {"edges": []})
            output = {}
            with (
                patch.object(pages.common, "CONTENT", root),
                patch.object(pages.common, "OUT", root),
            ):
                edges = pages.publish_relations(
                    SimpleNamespace(emit_json=output.__setitem__),
                    [dict(id="a", source_hash="one"), dict(id="b", source_hash="two")],
                )
            self.assertEqual(edges, graph["edges"])
            self.assertEqual(
                output["data/atlas.json"]["edges"][0]["target"], "article:b"
            )

    def test_inline_nodes_make_one_translation_unit(self):
        r = record("<p>もし<strong>判断</strong>できなければ、動かせない。</p>")
        rows, stream = source.units(r, "philosophy", {})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["source"], "もし判断できなければ、動かせない。")
        self.assertEqual(
            source.restore(rows[1], "If you cannot ⟦0⟧decide⟦1⟧, you cannot move it."),
            "If you cannot <strong>decide</strong>, you cannot move it.",
        )
        for invalid in ("If you can decide.", "⟦1⟧judge⟦0⟧", "⟦0⟧⟦0⟧judge⟦1⟧"):
            with self.assertRaises(ValueError):
                source.restore(rows[1], invalid)
        self.assertEqual(sum(k == "unit" for k, v in stream), 2)

    def test_direct_sources_never_use_polished_text(self):
        r = record('<p>原文 <a href="https://example.org">Link</a></p>')
        rows, _ = source.units(r, "notice", {})
        row = rows[1]
        self.assertEqual(row["source"], "原文 Link")
        self.assertNotIn("href", row["protected"])
        self.assertEqual(
            source.restore(row, row["protected"]).count('href="https://example.org"'), 1
        )

    def test_prose_layout_preserves_anchors_quotes_images_and_inline_spaces(self):
        r = record(
            '<h5 id="sec">題</h5><p id="gap"><br></p><p><br></p><blockquote><p>A <span>word</span> B</p></blockquote><figure><img src="archive-media:abc.png" alt="甲"></figure>'
        )
        output, headings = source.formatted(r, "research")
        self.assertEqual(headings, [dict(id="sec", text="題", level=2)])
        self.assertIn("A word B", output)
        self.assertIn('id="gap"', output)
        self.assertIn('<img src="archive-media:abc.png" alt="甲">', output)

    def test_poetry_preserves_empty_lines_and_repetition(self):
        markup = "<p>A<br><br>A\nB</p><p><br></p>"
        r = record(markup)
        self.assertEqual(source.formatted(r, "lyrics")[0], markup)
        rows, stream = source.units(r, "lyrics", {})
        self.assertEqual([x["source"] for x in rows[1:]], ["A", "A", "B"])
        self.assertEqual(len(set(x["id"] for x in rows)), 4)
        self.assertEqual(stream.count(("html", "<br>")), 3)

    def test_projection_preserves_unambiguous_words_and_wrappers(self):
        row = source.units(
            record("<p><strong>「1年間に365作品」</strong></p>"), "technical", {}
        )[0][1]
        en = source.align(row, '"365 works in one year"')
        self.assertEqual(direct.accept_shape(row, en), "“365 works in 1 year”")
        self.assertIn("<strong>", source.restore(row, en))
        with self.assertRaises(ValueError):
            direct.accept_shape(row, source.align(row, "365 works in two years"))
        with self.assertRaises(ValueError):
            direct.accept_shape(row, en + " 1842")

    def test_extractive_summary_has_verbatim_source(self):
        r = record(
            "<p>私たちは制度の成立について問いを立てた。</p><p>原文にある第二の論点を述べる。</p>"
        )
        rows, _ = source.units(r, "research", {})
        result = tracks.summary(r, "research", dict(hash="old", slots=[100]), rows)
        self.assertTrue(result)
        for span in result:
            self.assertIn(span["text"], r["html"])

    def test_english_release_ignores_copyedit_but_binds_all_units(self):
        r = record("<p>原文</p>")
        rows, stream = source.units(r, "short", {})
        units = {
            x["id"]: dict(
                state="semantic",
                en="Text",
                review=dict(
                    verdict="faithful", source_quote=x["source"], target_quote="Text"
                ),
            )
            for x in rows
        }
        state = dict(
            source_hash=r["source_hash"],
            units=units,
            whole=dict(verdict="faithful", windows=[dict(verdict="faithful")]),
        )
        self.assertIsNotNone(direct.release(r, rows, stream, state))
        units[rows[0]["id"]]["state"] = "review"
        self.assertIsNone(direct.release(r, rows, stream, state))

    def test_polish_independent_of_english_and_stale_source(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(tracks, "POLISH", Path(tmp)),
        ):
            r = record("<p>原文</p>")
            editions.atomic(
                Path(tmp) / (r["id"] + ".json"),
                dict(hash="abc", status="owner", lines=["見出し", "元の文章"]),
            )
            self.assertEqual(
                tracks.checked_polish(r), ("owner", ["見出し", "元の文章"])
            )
            self.assertEqual(
                tracks.checked_polish(dict(r, source_hash="new")), ("pending", None)
            )

    def test_unsubstantiated_objection_cannot_certify(self):
        issue = dict(verdict="faithful", source_quote="別記事", target_quote="example")
        self.assertFalse(direct.evidence_ok(issue, "原文", "example"))


if __name__ == "__main__":
    unittest.main()
