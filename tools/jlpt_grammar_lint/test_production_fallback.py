"""Offline regression test for the Production Front Template without JavaScript.

Run with tools/headless_import/.venv/bin/python tools/jlpt_grammar_lint/test_production_fallback.py.
Requires a local Chrome installation and pdftotext.
"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from anki.collection import Collection


ROOT = Path(__file__).resolve().parents[2]
NOTE_TYPE = ROOT / "note-types/Japanese_JLPT_Grammar"
CHROME = os.environ.get(
    "CHROME_BIN", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)


class ProductionFallbackTests(unittest.TestCase):
    def test_no_javascript_gaps_each_answer_and_keeps_context_and_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            col = Collection(str(tmp / "test.anki2"))
            try:
                models = col.models
                model = models.new("Production fallback test")
                fields = ["GrammarID"]
                for i in range(1, 6):
                    fields.extend([f"Example{i}", f"Example{i}_Translation"])
                for name in fields:
                    models.add_field(model, models.new_field(name))
                template = models.new_template("Production")
                template["qfmt"] = (NOTE_TYPE / "card-types/Production/front.html").read_text()
                template["afmt"] = "answer"
                models.add_template(model, template)
                models.add(model)
                note = col.new_note(model)
                note["GrammarID"] = "001_0001"
                note["Example1"] = "前[まえ]<b>秘密[ひみつ]</b> 中[なか]<b>答[こた]え</b> 後[あと]"
                note["Example1_Translation"] = "Translation hint"
                col.add_note(note, 1)
                question = note.cards()[0].render_output().question_text
                self.assertIn("前<b>秘密</b>中<b>答え</b>後", question)
                self.assertIn('<div id="jlpt-front-slots" hidden>', question)
            finally:
                col.close()

            html = tmp / "front.html"
            html.write_text(
                '<meta charset="utf-8"><style>'
                + (NOTE_TYPE / "style.css").read_text()
                + '</style><div class="card">'
                + question
                + '</div><script>document.body.append("JAVASCRIPT RAN")</script>',
                encoding="utf-8",
            )
            for javascript in (False, True):
                with self.subTest(javascript=javascript):
                    chrome_dir = tmp / f"chrome-{javascript}"
                    profile = chrome_dir / "Default"
                    profile.mkdir(parents=True)
                    # Chrome's per-profile content setting, verified by the script sentinel.
                    (profile / "Preferences").write_text(json.dumps({
                        "profile": {
                            "default_content_setting_values": {
                                "javascript": 1 if javascript else 2
                            }
                        }
                    }))
                    pdf = tmp / f"front-{javascript}.pdf"
                    subprocess.run(
                        [
                            CHROME, "--headless", "--disable-gpu",
                            "--disable-background-networking",
                            "--host-resolver-rules=MAP * ~NOTFOUND",
                            f"--user-data-dir={chrome_dir}",
                            "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                            html.as_uri(),
                        ],
                        check=True, capture_output=True, timeout=30,
                    )
                    text = subprocess.run(
                        ["pdftotext", "-layout", str(pdf), "-"],
                        check=True, capture_output=True, text=True, timeout=10,
                    ).stdout
                    self.assertEqual("JAVASCRIPT RAN" in text, javascript)
                    self.assertNotIn("秘密", text)
                    self.assertNotIn("答え", text)
                    self.assertIn("前", text)
                    self.assertIn("中", text)
                    self.assertIn("後", text)
                    self.assertEqual(text.count("＿＿＿"), 2)
                    self.assertIn("Translation hint", text)


if __name__ == "__main__":
    unittest.main()
