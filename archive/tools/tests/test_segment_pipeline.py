from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
import editions as ed
import edition_certify as cert
import edition_cohort as cohort_gate
from edition_inference import keyed
import edition_pipeline as pipe
import edition_peer as peer
import edition_quality as qa
import edition_segments as seg


def article(body, title="試験", nid="n123abc"):
    return dict(id=nid, title=title, html=body, source_hash=ed.digest([title, body]))


def structure(r, old=None, kind="philosophy"):
    return seg.plan(r, dict(literary=[], genres={r["id"]: kind}), old)


def codes(text, translation):
    row = dict(id="s1", text=text, role="sentence")
    return {
        i["code"]
        for i in qa.segment_checks(row, dict(ja=text, en=translation), "philosophy")
    }


class PipelineTests(unittest.TestCase):
    def test_prose_layout_retains_anchors_captions_and_poetic_spacing(self):
        html = '<p id="intro"><br></p><p>本文。</p><p><br></p><p id="extra"><br></p><p>次。</p><figure><img alt="画像"><figcaption>説明</figcaption></figure><figure><figcaption></figcaption></figure>'
        cleaned, stats = ed.prose_layout(html)
        self.assertEqual(stats, dict(empty_paragraphs=2, empty_captions=1))
        self.assertIn('<span id="intro"></span>', cleaned)
        self.assertIn('<span id="extra"></span>', cleaned)
        self.assertIn("<figcaption>説明</figcaption>", cleaned)
        r = article(html)
        lines = ed.segments(r)[2]
        self.assertEqual(ed.body(r, lines, "", literary=True), html)
        self.assertEqual(ed.body(r, lines, ""), cleaned)

    def test_invalid_cohort_record_keeps_other_article_results(self):
        ids = [str(i) for i in range(50)]
        with (
            patch.object(common, "read_json", return_value=ids),
            patch.object(
                cohort_gate,
                "candidate",
                side_effect=[ValueError("invalid evidence")]
                + [("hash", "held", None, False)] * 49,
            ),
        ):
            result = cohort_gate.evaluate()
        self.assertEqual(result["completed"], 49)
        self.assertEqual(result["errors"], {"0": "invalid evidence"})

    def test_inline_emphasis_does_not_repeat_the_next_translation(self):
        r = article(
            "<p>だからこそ極めて<strong>慎重に設計された存在コントラクト</strong>なのである。</p>"
        )
        plan = structure(r)
        rows = plan["rows"]
        en = [
            "Title",
            "This is an existence contract designed with extreme caution,",
            "existence contract designed with extreme caution.",
            "so it is.",
        ]
        values = {x["id"]: dict(en=en[x["slot"]]) for x in rows}
        self.assertEqual(
            seg.duplicated_inline(rows, values, "technical"),
            [
                (
                    rows[1]["id"],
                    rows[2]["id"],
                    "existence contract designed with extreme caution",
                )
            ],
        )
        self.assertEqual(seg.duplicated_inline(rows, values, "lyrics"), [])
        self.assertTrue(ed.abstract_label("🔥 結論："))
        self.assertFalse(ed.abstract_label("結論は保留する。"))

    def test_expansion_requires_current_complete_sample_and_no_major_misses(self):
        gate = dict(
            completed=50,
            passed=45,
            required=45,
            fingerprint="batch",
            reviewed=["sample"],
        )
        review = dict(fingerprint="batch", major=False, sample=["sample"])
        self.assertTrue(cohort_gate.qualifies(gate, review))
        for updated in [
            dict(gate, passed=44),
            dict(gate, completed=49),
            dict(gate, reviewed=[]),
        ]:
            self.assertFalse(cohort_gate.qualifies(updated, review))
        self.assertFalse(cohort_gate.qualifies(gate, dict(review, major=True)))
        self.assertFalse(cohort_gate.qualifies(gate, dict(review, fingerprint="old")))

    def test_cohort_has_no_overlap_and_uses_public_sources(self):
        cohort = common.read_json(pipe.COHORT)
        self.assertEqual(len(set(cohort)), 50)
        self.assertEqual(len(cohort), 50)
        self.assertFalse(set(cohort) & set(common.read_json(ed.POLICY)["pilot"]))
        self.assertTrue(set(cohort) <= set(ed.manifest()))

    def test_ids_survive_insertions_and_anchored_edits(self):
        r = article(
            '<h2 id="sec">要旨</h2><p id="a">一文。二文。</p><p>繰り返す。</p><p>繰り返す。</p>'
        )
        old = structure(r)
        new = structure(
            article(
                "<p>あとから追加。</p>" + r["html"].replace("二文。", "二番目の文。")
            ),
            old,
        )
        self.assertEqual(len({s["id"] for s in new["rows"]}), len(new["rows"]))
        self.assertEqual(
            [x["id"] for x in old["rows"]],
            [x["id"] for x in new["rows"] if x["text"] != "あとから追加。"],
        )
        self.assertEqual(
            next(x["role"] for x in new["rows"] if x["text"] == "要旨"), "heading"
        )

    def test_inline_markup_remains_in_the_same_sentence(self):
        rows = structure(
            article('<p id="p">私は<strong>構成者</strong>です。次の文。</p>')
        )["rows"]
        self.assertEqual(len({r["sentence_id"] for r in rows[1:4]}), 1)
        self.assertNotEqual(rows[3]["sentence_id"], rows[4]["sentence_id"])
        self.assertEqual(rows[2]["paragraph_id"], rows[4]["paragraph_id"])

    def test_lineation_blank_stanzas_and_duplicate_refrains(self):
        r = article("<p>私。君。<br><br>歌う<br>歌う</p>")
        for kind in ("poetry", "lyrics"):
            plan = structure(r, kind=kind)
            rows = plan["rows"]
            self.assertEqual(
                [x["text"] for x in rows[1:]], ["私。君。", "歌う", "歌う"]
            )
            self.assertEqual(len({x["line_id"] for x in rows[1:]}), 3)
            vals = {x["id"]: dict(en=x["text"], ja=x["text"]) for x in reversed(rows)}
            self.assertEqual(ed.body(r, seg.assemble(plan, vals, "ja"), ""), r["html"])
            self.assertEqual(seg.edit("   意味。\t", kind), "   意味。\t")
            with self.assertRaises(ValueError):
                seg.assemble(plan, {}, "en")

    def test_historical_pilot_faults(self):
        cases = [
            (
                "nd355af027364",
                "もうどうでもいい",
                "Where is Luffy?",
                {"name", "subject_predicate"},
            ),
            ("nf0d274419458", "アヘン", "Heroin", {"name"}),
            ("n6abb7f56d444", "立憲民主党", "CDJ", {"name"}),
            ("nfd1f29504bd3", "意思決定が止まる", "It stops.", {"subject_predicate"}),
            ("nd2115b7ea643", "監修料", "editing fees", {"term"}),
            ("n604b7c17a398", "タイパ。", "Recommendations.", {"term"}),
            ("n74ca97dcb0d4", "コストがある", "Kindness", {"line_drift"}),
        ]
        for nid, needle, incorrect, expected in cases:
            with self.subTest(nid=nid):
                words = ed.segments(ed.article(nid))[2]
                source = next(s for s in words if needle in s)
                self.assertTrue(expected <= codes(source, incorrect))

    def test_strength_date_quotes_script_and_edits(self):
        self.assertIn("strength", codes("そうかもしれない", "It certainly is."))
        self.assertIn("negation", codes("理由ではない", "It is the reason."))
        self.assertIn("number_date", codes("2024年5月3日", "2025-05-03"))
        self.assertIn("quotation", codes("「私は思う」と語った", "He thought."))
        self.assertIn("japanese", codes("構成者", "The author is 人間"))
        r = dict(text="額は１万円。", role="sentence", id="s1")
        findings = qa.segment_checks(
            r, dict(ja="額は２万円。", en="The amount is 1 man yen."), "short"
        )
        self.assertIn("semantic_edit", {x["code"] for x in findings})
        self.assertNotIn("number_date", codes("２０２４年", "2024"))

    def test_embedding_flag_requires_independent_semantic_evidence(self):
        r = article("<p>確認する。</p>")
        plan = structure(r)
        rows = plan["rows"]
        state = dict(
            values={x["id"]: dict(ja=x["text"], en="Review it.") for x in rows}
        )
        with (
            patch.object(
                qa.edition_evidence,
                "compare",
                return_value={"flags": [{"slot": 1, "nearer_slot": 0}]},
            ),
            patch.object(qa, "opinions", return_value=[]) as review,
        ):
            issues, emb = qa.audit(r, {}, plan, state, lambda: False)
            self.assertEqual(issues, [])
            self.assertTrue(emb["flags"])
            self.assertTrue(review.call_args.args[-2])

    def test_failed_article_does_not_stop_next(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(pipe, "STATE", Path(root)),
            patch.object(ed, "manifest", return_value={"n123abc": {}, "n456def": {}}),
            patch.object(
                pipe, "process", side_effect=[RuntimeError("offline"), "passed"]
            ),
        ):
            result = pipe.run(["n123abc", "n456def"], log=lambda _: None)
            self.assertEqual(result, {"error": 1, "passed": 1})
            self.assertEqual(
                common.read_json(pipe.files("n123abc")[2])["status"], "error"
            )

    def test_interrupted_translation_resumes_missing_ids_only(self):
        r = article("<p>前。後。</p>")
        plan = structure(r)
        rows = plan["rows"]
        state = dict(
            values={rows[0]["id"]: dict(ja="題", en="Original title")}, attempts={}
        )
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(pipe, "STATE", Path(root)),
            patch.object(
                ed, "infer", return_value={x["id"]: "Line." for x in rows[1:]}
            ) as model,
        ):
            pipe.translate(r, {"model": "local", "instruction": ""}, plan, state)
            self.assertEqual(
                set(model.call_args.args[2]["translate_only"]),
                {x["id"] for x in rows[1:]},
            )
            pipe.translate(r, {"model": "local", "instruction": ""}, plan, state)
            self.assertEqual(model.call_count, 1)
            self.assertEqual(state["values"][rows[0]["id"]]["en"], "Original title")

    def test_changed_payload_cannot_reuse_verification(self):
        r = article("本文")
        d = dict(
            id=r["id"],
            source_hash=r["source_hash"],
            en=["Title"],
            review="machine",
            issues=[],
        )
        d["quality_gate"] = dict(
            version=pipe.VERSION,
            evidence=qa.EVIDENCE_VERSION,
            passed=True,
            digest=qa.seal(d),
        )
        self.assertTrue(qa.eligible(r, d))
        d["en"][0] = "Changed"
        self.assertFalse(qa.eligible(r, d))

    def test_changed_source_reuses_only_unchanged_context_and_drops_review(self):
        original = article("<p>朝。昼。夕。夜。</p>")
        updated = article("<p>朝。昼。夕。真夜中。</p>")
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(pipe, "STATE", Path(tmp)),
            patch.object(ed, "article", side_effect=[original, updated]),
        ):
            _, _, plan, first = pipe.start(original["id"])
            first["values"] = {
                x["id"]: dict(ja=x["text"], en="prior translation")
                for x in plan["rows"]
            }
            first["decisions"] = {"old": "owner"}
            first["review"] = "owner"
            ed.atomic(pipe.files(original["id"])[1], first)
            _, _, new, state = pipe.start(updated["id"])
            reused = {x["text"] for x in new["rows"] if x["id"] in state["values"]}
            self.assertEqual(reused, {"試験", "朝。", "昼。"})
            self.assertEqual(state["review"], "machine")
            self.assertNotIn("decisions", state)

    def test_abstract_completes_contrasting_clauses(self):
        r = article("<p>選ぶのではなく、</p><p>選ばれた。</p>")
        plan = structure(r)
        state = dict(
            values={
                x["id"]: dict(
                    ja=x["text"],
                    en=["Title", "They did not choose,", "they were chosen."][
                        x["slot"]
                    ],
                )
                for x in plan["rows"]
            },
            reviews={},
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(pipe, "STATE", Path(tmp)),
            patch.object(
                ed,
                "infer",
                return_value=dict(
                    abstract=1, topic=[], question=[], points=[], conclusion=[]
                ),
            ),
        ):
            out = qa.extract_metadata(r, {"model": "local"}, plan, state, lambda: False)
            self.assertEqual(out["abstract_slots"], [1, 2])
            self.assertEqual(
                out["summary_en"], "They did not choose, they were chosen."
            )

    def test_reported_actions_and_specialties_are_not_invented(self):
        self.assertIn(
            "source_fact",
            codes("面白半分で質問した。", "I asked with a mischievous grin."),
        )
        self.assertIn(
            "source_fact", codes("心療内科を受診した。", "I saw a psychiatrist.")
        )
        self.assertNotIn(
            "source_fact", codes("面白半分で質問した。", "I asked half for fun.")
        )

    def test_shopping_causative_does_not_reverse_agency(self):
        source = "選ばされたのではなく、自分で選んでいる。"
        self.assertIn(
            "source_fact",
            codes(source, "You aren't being chosen; you're choosing yourself."),
        )
        self.assertNotIn(
            "source_fact",
            codes(
                source,
                "You weren’t steered into choosing it. You chose it for yourself.",
            ),
        )

    def test_real_cohort_counter_spellings_and_model_id_leak(self):
        self.assertTrue(seg.same_quantities("第3フェーズ", "the third phase"))
        self.assertTrue(
            seg.same_quantities(
                "月に1回、唯一無二の存在", "once a month, one of a kind"
            )
        )
        self.assertTrue(seg.same_quantities("1億円", "100 million yen"))
        self.assertFalse(seg.same_quantities("3件", "four cases"))
        self.assertFalse(seg.same_quantities("5億円", "5 million yen"))
        self.assertIn("source_fact", codes("と言われる。", "s7a67a0cc5819d8"))

    def test_release_requires_a_second_model_and_every_current_span(self):
        r = article("本文")
        d = dict(
            id=r["id"],
            source_hash=r["source_hash"],
            model="A",
            review="machine",
            issues=[],
            segments=[dict(id="s1", en="text")],
        )
        d["quality_gate"] = dict(
            version=pipe.VERSION,
            evidence=qa.EVIDENCE_VERSION,
            passed=True,
            digest=qa.seal(d),
        )
        self.assertFalse(cert.publishable(r, d))
        proof = dict(version=cert.VERSION, model="A", segments=1, digest=qa.seal(d))
        d["quality_gate"]["independent"] = proof
        self.assertFalse(cert.publishable(r, d))
        proof["model"] = "B"
        self.assertTrue(cert.publishable(r, d))
        proof["segments"] = 0
        self.assertFalse(cert.publishable(r, d))
        proof["segments"] = 1
        d["segments"][0]["en"] = "edited"
        self.assertFalse(cert.publishable(r, d))

    def test_truncated_repair_splits_only_requested_ids(self):
        request = {
            "targets": {"a": "one", "b": "two"},
            "repair_only_these_defects": {"a": "x", "b": "y"},
            "context": "same",
        }
        with patch.object(
            ed,
            "infer",
            side_effect=[
                ValueError("Model output reached its token limit"),
                {"a": "A"},
                {"b": "B"},
            ],
        ) as model:
            self.assertEqual(
                keyed("local", "fix", request, "targets", ed.TEXT, output=100),
                {"a": "A", "b": "B"},
            )
            for call in model.call_args_list[1:]:
                part = call.args[2]
                self.assertEqual(
                    set(part["targets"]), set(part["repair_only_these_defects"])
                )
                self.assertEqual(part["context"], "same")

    def test_date_order_amount_format_and_polarity(self):
        self.assertEqual(
            seg.quantities("２０２４年５月３日に1,000円"),
            seg.quantities("1000 yen on May 3, 2024"),
        )
        self.assertNotEqual(
            seg.quantities("2024年5月3日"), seg.quantities("2024-03-05")
        )
        self.assertNotEqual(seg.quantities("−20"), seg.quantities("20"))

    def test_independent_verifier_cannot_clear_changed_numbers(self):
        r = article("<p>100円。</p>")
        plan = structure(r)
        sid = plan["rows"][1]["id"]
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(pipe, "STATE", Path(root)),
            patch.object(ed, "article", return_value=r),
            patch.object(ed, "infer") as model,
        ):
            ip, cp, rp = pipe.files(r["id"])
            ed.atomic(ip, plan)
            ed.atomic(
                cp,
                dict(
                    source_hash=r["source_hash"],
                    values={sid: dict(ja="100円。", en="200 yen.")},
                ),
            )
            ed.atomic(
                rp,
                dict(
                    status="held",
                    source_hash=r["source_hash"],
                    issues=[qa.item("number_date", sid)],
                ),
            )
            self.assertEqual(peer.compare(r["id"], lambda: False), "held")
            model.assert_not_called()
            self.assertEqual(common.read_json(rp)["issues"][0]["code"], "number_date")

    def test_targeted_decision_expires_on_any_change_to_pair_or_source(self):
        issue = qa.item("context", "s123", "Review the speaker")
        state = dict(
            source_hash="one",
            values={"s123": {"en": "I said it.", "ja": "私が言った。"}},
        )
        key = qa.decision_id(issue, state)
        state["decisions"] = {key: {"by": "independent_machine"}}
        self.assertEqual(qa.unresolved([issue], state), [])
        state["values"]["s123"]["en"] = "She said it."
        self.assertEqual(qa.unresolved([issue], state), [issue])
        state["values"]["s123"]["en"] = "I said it."
        state["source_hash"] = "two"
        self.assertEqual(qa.unresolved([issue], state), [issue])

    def test_unverifiable_objection_cannot_trigger_automatic_rewrite(self):
        r = article("<p>Chat GPTで書く。</p>")
        plan = structure(r)
        row = plan["rows"][1]
        sid = row["id"]
        state = dict(
            values={
                x["id"]: dict(ja=x["text"], en="I write with Chat GPT.")
                for x in plan["rows"]
            }
        )
        accused = dict(qa.item("name", sid, "Chat GPT is missing."), via="model")
        response = {
            sid: dict(
                verdict="defect",
                source_quote="架空の引用",
                target_quote="not in the target",
                reason="It was omitted.",
            )
        }
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(pipe, "STATE", Path(root)),
            patch.object(ed, "infer", return_value=response),
        ):
            result = qa.adjudicate(
                r, {"model": "local"}, plan, state, [accused], lambda: False
            )
        self.assertFalse(result[0]["actionable"])

    def test_failed_repair_rolls_back_and_keeps_its_evidence(self):
        r = article("<p>揺れる。</p>")
        plan = structure(r)
        sid = plan["rows"][1]["id"]
        state = dict(
            source_hash=r["source_hash"],
            recipe="demo",
            values={x["id"]: dict(ja=x["text"], en="It sways.") for x in plan["rows"]},
        )
        original = dict(state["values"][sid])
        bad = [qa.item("strength", sid, "Loss of ambiguity")]

        def attempt(*args):
            state["values"][sid] = dict(ja=original["ja"], en="It is perfectly stable.")

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(pipe, "STATE", Path(tmp) / "work"),
            patch.object(ed, "EDITIONS", Path(tmp) / "public"),
            patch.object(qa, "assess", return_value=(bad, {})),
            patch.object(pipe, "translate", side_effect=attempt),
        ):
            self.assertEqual(
                qa.finish(r, {}, plan, state, "verify", lambda: False), "held"
            )
            self.assertEqual(state["values"][sid], original)
            self.assertFalse(state["repair_history"][sid]["accepted"])
            self.assertNotIn("pending_repair", state)
