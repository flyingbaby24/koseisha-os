import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import common
import edition_abstracts as ab
import edition_direct as direct
import edition_queue as queue
import editions as ed


class CandidateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        self.r = dict(
            id="n123456", source_hash="hash", title="題", html="<p>数は2。</p>"
        )
        self.progress = {
            "n123456": dict(
                hash="hash", genre="research", summary=[dict(id="a", text="数は2。")]
            )
        }
        for ctx in (
            patch.object(ab, "PRIVATE", self.root / "private"),
            patch.object(ab, "PUBLIC", self.root / "public"),
            patch.object(ed, "article", return_value=self.r),
        ):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_queue_scans_raw_importer_shape_and_retains_both_tracks(self):
        state = {}
        with patch.object(
            ed, "manifest", return_value={self.r["id"]: {"source_hash": "hash"}}
        ):
            queue.scan(state, self.progress)
        job = state["jobs"][self.r["id"]]
        self.assertGreater(job["full_chars"], 0)
        self.assertEqual((job["full"], job["abstract"]), ("pending", "pending"))

    def test_generation_and_model_verification_never_publish(self):
        candidate = dict(title="Title", passages=["The number is 2."])
        verdict = dict(
            verdict="faithful",
            source_quote="数は2",
            target_quote="number is 2",
            reason="numerical agreement",
        )
        with patch.object(
            ed,
            "infer",
            side_effect=[
                {"n123456": {"title": "Title", "excerpts": {"a": "The number is 2."}}},
                {"n123456": verdict},
            ],
        ):
            ab.generate([self.r], self.progress)
            ab.validate([self.r], self.progress)
        state = ab.read(self.r, self.progress)
        self.assertEqual(state["status"], "machine")
        self.assertIsNone(ab.published(self.r, self.progress))
        ab.approve(
            self.r,
            self.progress,
            candidate,
            "Codex",
            "Compared the two source passages",
            ed.digest(state),
        )
        self.assertEqual(ab.published(self.r, self.progress)["review"], "quality")
        altered = {
            "n123456": dict(
                hash="hash", genre="research", summary=[dict(id="b", text="数は3。")]
            )
        }
        self.assertIsNone(ab.published(self.r, altered))
        self.assertEqual(ab.read(self.r, altered)["status"], "pending")

    def test_published_full_text_still_gets_an_independent_candidate(self):
        out = self.root / "public-site"
        published = out / "en/articles" / self.r["id"] / "index.html"
        published.parent.mkdir(parents=True)
        published.write_text("Published full edition", encoding="utf8")
        with (
            patch.object(common, "OUT", out),
            patch.object(
                ed, "manifest", return_value={self.r["id"]: {"source_hash": "hash"}}
            ),
        ):
            state = {}
            queue.scan(state, self.progress)
            m = queue.summary(state)
            self.assertTrue(state["jobs"][self.r["id"]]["full_public"])
            self.assertEqual((m["full"]["remaining"], m["full"]["published"]), (1, 1))

    def test_edit_rejects_stale_snapshot_and_missing_excerpt(self):
        state = ab.read(self.r, self.progress)
        with self.assertRaises(ValueError):
            ab.edit(
                self.r,
                self.progress,
                dict(title="Title", passages=[]),
                ed.digest(state),
            )
        with self.assertRaises(ValueError):
            ab.edit(
                self.r,
                self.progress,
                dict(title="Title", passages=["The number is 2."]),
                "old",
            )

    def test_incomplete_saved_abstract_resumes_by_source_anchor(self):
        state = ab.read(self.r, self.progress)
        state.update(
            candidate=dict(title="Old title", passages=[]), status="incomplete"
        )
        ed.atomic(ab.PRIVATE / (self.r["id"] + ".json"), state)
        self.assertEqual(ab.stage(state), "partial")
        with patch.object(
            ed,
            "infer",
            return_value={
                self.r["id"]: {"title": "Title", "excerpts": {"a": "The number is 2."}}
            },
        ) as infer:
            ab.generate([self.r], self.progress)
            ab.generate([self.r], self.progress)
            self.assertEqual(infer.call_count, 1)
        repaired = ab.read(self.r, self.progress)
        self.assertEqual(ab.stage(repaired), "candidate")
        self.assertTrue(list((self.root / "abstract-repairs").glob("*.json")))
        self.assertIsNone(ab.published(self.r, self.progress))

    def test_rate_includes_measured_partial_work_without_counting_missing_text(self):
        jobs = {
            "a": dict(
                full="partial",
                full_chars=100,
                full_observed_chars=80,
                full_seconds=40,
                abstract="pending",
                abstract_chars=20,
            )
        }
        metrics = queue.summary({"jobs": jobs})["full"]
        self.assertEqual(metrics["remaining"], 1)
        self.assertEqual(metrics["chars_per_second"], 2)
        self.assertEqual(metrics["eta_hours"], round(10 / 3600, 2))

    def test_original_concept_cannot_silently_turn_into_generic_composer(self):
        src = {"title": "構成者の思考", "passages": ["原文"]}
        flags = ab.issues(
            self.r,
            src,
            {"title": "A composer's thinking", "passages": ["Original text"]},
        )
        self.assertIn("glossary: 構成者 → Kōseisha", flags)

    def test_damaged_private_translation_does_not_block_summary(self):
        with (
            patch.object(direct, "PRIVATE", self.root),
            patch.object(
                ed, "manifest", return_value={self.r["id"]: {"source_hash": "hash"}}
            ),
        ):
            (self.root / (self.r["id"] + ".json")).write_text("{", encoding="utf8")
            state = {}
            queue.scan(state, self.progress)
            job = state["jobs"][self.r["id"]]
            self.assertEqual((job["full"], job["abstract"]), ("hold", "pending"))

    def test_model_finding_is_provisional(self):
        self.assertEqual(
            direct.triage(
                dict(state="review", en="not true", review=dict(verdict="major"))
            ),
            "uncertain",
        )
        self.assertEqual(
            direct.triage(dict(state="review", issue="missing response")), "omission"
        )
        self.assertEqual(
            direct.triage(dict(state="owner", disposition="false_positive")),
            "false_positive",
        )

    def test_generation_counts_review_candidates_and_estimates_from_completed_work(
        self,
    ):
        jobs = {
            "a": dict(
                full="candidate",
                full_chars=100,
                full_seconds=20,
                full_review="review",
                abstract="published",
                abstract_chars=2,
            ),
            "b": dict(
                full="partial", full_chars=50, abstract="pending", abstract_chars=3
            ),
        }
        m = queue.summary(dict(jobs=jobs))
        self.assertEqual(
            (
                m["full"]["remaining"],
                m["full"]["review"],
                m["full"]["chars_per_second"],
            ),
            (1, 1, 5),
        )
        self.assertIsNone(m["abstract"]["eta_hours"])
