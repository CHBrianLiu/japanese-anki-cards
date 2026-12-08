"""Unit tests for note-types/Japanese_JLPT_Grammar/tools/lint/lint.py.

Run with:
    tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/test_lint.py
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint  # noqa: E402


SAMPLE_SYLLABUS = {
    "001_0001": {
        "grammar_id": "001_0001",
        "level": "N4",
        "chapter": 1,
        "order": 1,
        "label": "～く・～に (adverbs)",
        "slug": "n4/ku-ni-adverbs",
        "file": "001_n4_ch01.yaml",
        "deck": "Japanese::JLPT::N4::Grammar",
    },
    "101_0001": {
        "grammar_id": "101_0001",
        "level": "N3",
        "chapter": 1,
        "order": 1,
        "label": "～うちに・～ないうちに",
        "slug": "n3/uchi-ni-nai-uchi-ni",
        "file": "101_n3_ch01.yaml",
        "deck": "Japanese::JLPT::N3::Grammar",
    },
}

SAMPLE_CONFIG = {
    "notetype": "Japanese_JLPT_Grammar",
    "fields": [
        {"name": "GrammarID", "required": True},
        {"name": "GrammarPoint", "required": True},
        {"name": "Level", "required": True},
        {"name": "Meaning", "required": True},
        {"name": "Formation", "required": True},
        {"name": "Explanation", "required": True},
        {"name": "Example1", "required": True},
        {"name": "Example1_Translation", "required": True},
        {"name": "Example2", "required": True},
        {"name": "Example2_Translation", "required": True},
        {"name": "Example3", "required": True},
        {"name": "Example3_Translation", "required": True},
        {"name": "Example4", "required": True},
        {"name": "Example4_Translation", "required": True},
        {"name": "Example5", "required": False},
        {"name": "Example5_Translation", "required": False},
        {"name": "Related_Similar", "required": False},
        {"name": "Related_Opposite", "required": False},
        {"name": "Related_LookAlike", "required": False},
        {"name": "Notes", "required": False},
        {"name": "SyllabusRef", "required": True},
        {"name": "Tags", "required": False},
    ],
}


class ExampleLintTests(unittest.TestCase):
    def test_valid_examples_pass(self):
        good = [
            "教室[きょうしつ]に<b>入[はい]ると</b>、 先生[せんせい]が 話[はな]していた。",
            "行[い]く<b>前[まえ]に</b> 電話[でんわ]してください。",
            "「<b>本当[ほんとう]に</b>」と 彼[かれ]は 言[い]った。",
            "<b>冷[さ]めないうちに</b>どうぞ 召[め]し 上[あ]がってください。",
            "<b>お 菓子[かし]</b>を 買[か]って 帰[かえ]った。",
            "使[つか]え<b>ば</b> 使[つか]う<b>ほど</b> 慣[な]れてくる。",
        ]
        for s in good:
            with self.subTest(sentence=s):
                res = lint.LintResult()
                lint.lint_example_sentence(s, "test", res)
                self.assertEqual(res.errors, [], s)

    def test_space_before_bold_fails(self):
        res = lint.LintResult()
        lint.lint_example_sentence("行[い]く <b>前[まえ]に</b> 電話[でんわ]する。", "test", res)
        self.assertTrue(any("before <b>" in e for e in res.errors), res.errors)

    def test_space_before_plain_kana_fails(self):
        res = lint.LintResult()
        lint.lint_example_sentence("<b>冷[さ]めない うちに</b> 食[た]べよう。", "test", res)
        self.assertTrue(any("stray space" in e for e in res.errors), res.errors)

    def test_missing_space_before_kanji_after_kana_or_punct_fails(self):
        for bad in (
            "この写真[しゃしん]を<b>見[み]て</b>ください。",
            "毎日[まいにち]、日本語[にほんご]を<b>勉強[べんきょう]する</b>。",
            "「本当[ほんとう]に」と<b>言[い]った</b>。",
        ):
            with self.subTest(sentence=bad):
                res = lint.LintResult()
                lint.lint_example_sentence(bad, "test", res)
                self.assertTrue(any("missing space before" in e for e in res.errors), res.errors)

    def test_unannotated_kanji_fails(self):
        res = lint.LintResult()
        lint.lint_example_sentence("<b>早[はや]く</b>起きてください。", "test", res)
        self.assertTrue(any("unannotated kanji" in e for e in res.errors), res.errors)

    def test_missing_bold_fails(self):
        res = lint.LintResult()
        lint.lint_example_sentence("早[はや]く 起[お]きてください。", "test", res)
        self.assertTrue(any("<b>" in e for e in res.errors), res.errors)


class EntryAndAnkiRenderTests(unittest.TestCase):
    def test_valid_entry_file_and_anki_render(self):
        yaml_text = """notetype: Japanese_JLPT_Grammar
deck: Japanese::JLPT::N4::Grammar

entries:
  - GrammarID: "001_0001"
    GrammarPoint: ～く・～に (adverbs)
    Level: N4
    Meaning: to turn adjectives into adverbs describing how an action is done
    Formation: い-adj (～い → ～く) + V / な-adj + に + V
    Explanation: Converts い-adjectives and な-adjectives into adverbs that modify a following verb.
    Example1: 明日[あした]はテストがあるので、<b>早[はや]く</b> 寝[ね]ます。
    Example1_Translation: I have a test tomorrow, so I will go to bed early.
    Example2: 図書室[としょしつ]では <b>静[しず]かに</b> 勉強[べんきょう]してください。
    Example2_Translation: Please study quietly in the library.
    Example3: 黒板[こくばん]の 字[じ]を <b>大[おお]きく</b> 書[か]いた。
    Example3_Translation: I wrote the letters on the blackboard large.
    Example4: 部屋[へや]を <b>きれいに</b> 掃除[そうじ]しました。
    Example4_Translation: I cleaned the room neatly.
    Example5:
    Example5_Translation:
    Related_Similar:
    Related_Opposite:
    Related_LookAlike:
      - grammar: ～くする・～にする
        level: N4
        note: Changes a state deliberately rather than merely describing how an action is performed.
        contrast: 部屋をきれいに掃除する vs. 部屋をきれいにする
    Notes:
    SyllabusRef: n4/ku-ni-adverbs
    Tags: JLPT::N4 JLPT::N4::ch01 needs_review
"""
        # Fix intentional space before <b> in Example2/3/4 test: wait, verify it actually fails if space before <b>!
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "001_n4_ch01.yaml"
            p.write_text(yaml_text, encoding="utf-8")
            bad_res = lint.lint_entry_file(p, SAMPLE_SYLLABUS, SAMPLE_CONFIG, run_anki_render=True)
            self.assertFalse(bad_res.ok)
            self.assertTrue(any("before <b>" in e for e in bad_res.errors), bad_res.errors)

            # Now remove space before <b> -> must pass both static and real Anki native render!
            fixed_text = yaml_text.replace(" <b>", "<b>")
            p.write_text(fixed_text, encoding="utf-8")
            good_res = lint.lint_entry_file(p, SAMPLE_SYLLABUS, SAMPLE_CONFIG, run_anki_render=True)
            self.assertEqual(good_res.errors, [])

            # Raw furigana bracket in Formation must fail
            bad_furi_field = fixed_text.replace("い-adj (～い → ～く) + V / な-adj + に + V", "V-ます-stem + 方[かた]")
            p.write_text(bad_furi_field, encoding="utf-8")
            res_raw = lint.lint_entry_file(p, SAMPLE_SYLLABUS, SAMPLE_CONFIG, run_anki_render=False)
            self.assertTrue(any("non-furigana field" in e for e in res_raw.errors), res_raw.errors)


class RelatedMapTests(unittest.TestCase):
    def test_reciprocity_and_external_targets(self):
        good_yaml = """entries:
  "001_0001":
    label: ～く・～に (adverbs)
    level: N4
    similar:
      - target_id: "101_0001"
        distinction: Test reciprocal link.
    opposite: []
    look_alike:
      - level: N5
        label: ～に (destination)
        distinction: Marks destination rather than manner.
        contrast: 学校に行く vs. 静かに話す
  "101_0001":
    label: ～うちに・～ないうちに
    level: N3
    similar:
      - target_id: "001_0001"
        distinction: Reciprocal link back.
    opposite: []
    look_alike: []
"""
        bad_yaml = """entries:
  "001_0001":
    label: ～く・～に (adverbs)
    level: N4
    similar:
      - target_id: "101_0001"
        distinction: One-way link should fail.
    opposite: []
    look_alike: []
  "101_0001":
    label: ～うちに・～ないうちに
    level: N3
    similar: []
    opposite: []
    look_alike: []
"""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "related-map.yaml"
            p.write_text(good_yaml, encoding="utf-8")
            self.assertEqual(lint.lint_related_map(p, SAMPLE_SYLLABUS).errors, [])

            p.write_text(bad_yaml, encoding="utf-8")
            bad = lint.lint_related_map(p, SAMPLE_SYLLABUS)
            self.assertTrue(any("Asymmetric similar link" in e for e in bad.errors), bad.errors)


if __name__ == "__main__":
    unittest.main()
