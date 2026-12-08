"""End-to-end public-CLI test suite for tools/headless_import (sandbox & isolated fixtures only)."""

from __future__ import annotations

import fcntl
import json
import os
import pickle
import plistlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

TOOL_SRC = Path(__file__).resolve().parent
REPO_ROOT = TOOL_SRC.parents[1]
if str(TOOL_SRC) not in sys.path:
    sys.path.insert(0, str(TOOL_SRC))

import sources as hi_sources
import targets as hi_targets


def _make_fake_app(root: Path, version_str: str = "26.09.4") -> Path:
    app = root / "Anki.app"
    plist = app / "Contents" / "Info.plist"
    plist.parent.mkdir(parents=True, exist_ok=True)
    with plist.open("wb") as handle:
        plistlib.dump({"CFBundleShortVersionString": version_str}, handle)
    return app


def _make_prefs21(base_dir: Path, profiles: list[str], last_loaded: str | None = None, *, extra_global: dict | None = None) -> Path:
    base_dir.mkdir(parents=True, exist_ok=True)
    prefs = base_dir / "prefs21.db"
    if prefs.exists():
        prefs.unlink()
    conn = sqlite3.connect(prefs)
    try:
        conn.execute("CREATE TABLE profiles (name TEXT PRIMARY KEY, data BLOB)")
        meta = {"ver": 1, "last_loaded_profile_name": last_loaded}
        if extra_global:
            meta.update(extra_global)
        conn.execute("INSERT INTO profiles (name, data) VALUES (?, ?)", ("_global", pickle.dumps(meta)))
        for name in profiles:
            conn.execute("INSERT INTO profiles (name, data) VALUES (?, ?)", (name, pickle.dumps({})))
        conn.commit()
    finally:
        conn.close()
    return prefs


def _write_fixture_note_type(
    repo_root: Path,
    *,
    name: str = "Headless_Preview_Fixture",
    fields: list[tuple[str, bool, str | None]] | None = None,
    templates: list[tuple[str, str, str]] | None = None,
    css: str = ".card { font-size: 16px; }\n",
    entries_files: dict[str, str] | None = None,
) -> Path:
    if fields is None:
        fields = [("CustomID", True, None), ("Text", True, None), ("Extra", False, None)]
    if templates is None:
        templates = [
            ("Primary", "{{Text}}", "{{FrontSide}}<hr>{{Extra}}"),
            ("Conditional", "{{#Extra}}{{Extra}}{{/Extra}}", "{{Text}}"),
        ]
    nt_dir = repo_root / "note-types" / name
    (nt_dir / "entries").mkdir(parents=True, exist_ok=True)

    schema_rows = "\n".join(
        f"| {idx} | `{fname}` | Field {fname} |" for idx, (fname, _, _) in enumerate(fields, 1)
    )
    card_rows = "\n".join(f"{idx}. **{tname}**" for idx, (tname, _, _) in enumerate(templates, 1))
    (nt_dir / "note-type.md").write_text(
        f"# {name}\n\n## Fields\n\n| # | Field | Purpose |\n|---|---|---|\n{schema_rows}\n\n"
        f"## Card Types\n{card_rows}\n\n## Target Deck\nPreview Sandbox::Target\n",
        encoding="utf-8",
    )
    (nt_dir / "style.css").write_text(css, encoding="utf-8")

    cfg_fields = []
    for fname, req, fmt in fields:
        line = f"  - name: {fname}\n    required: {'true' if req else 'false'}"
        if fmt:
            line += f"\n    format: {fmt}"
        cfg_fields.append(line)
    cfg_fields.append("  - name: Tags\n    required: false")
    (nt_dir / "entries" / "entries-config.yaml").write_text(
        f"notetype: {name}\nfields:\n" + "\n".join(cfg_fields) + "\n",
        encoding="utf-8",
    )

    for tname, qfmt, afmt in templates:
        cdir = nt_dir / "card-types" / tname
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / "front.html").write_text(qfmt, encoding="utf-8")
        (cdir / "back.html").write_text(afmt, encoding="utf-8")

    if entries_files:
        for filename, content in entries_files.items():
            (nt_dir / "entries" / filename).write_text(content, encoding="utf-8")
    return nt_dir


class HeadlessCLITestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="anki-hi-test-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.tool = self.root / "tools" / "headless_import"
        self.tool.mkdir(parents=True)
        for py_file in ("__init__.py", "__main__.py", "cli.py", "sources.py", "targets.py", "engine.py", "reporting.py"):
            shutil.copy2(TOOL_SRC / py_file, self.tool / py_file)
        self.app = _make_fake_app(self.root, "26.09.4")

        # Create a fresh sandbox via the public CLI.
        res = self.run_cli("sandbox", "create", "--anki-app", str(self.app), "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.sandbox = json.loads(res.stdout)
        self.sandbox_name = self.sandbox["sandbox"]
        self.collection = Path(self.sandbox["collection"])

        self.nt_dir = _write_fixture_note_type(
            self.root,
            entries_files={
                "fixture.yaml": (
                    "# Header comment preserved\n"
                    "notetype: Headless_Preview_Fixture\n"
                    "deck: Preview Sandbox::Target\n"
                    "entries:\n"
                    '  - CustomID: "001_0001"\n'
                    '    Text: "Changed"\n'
                    "    Extra: null\n"
                    '    Tags: "REPO_DELETE"\n'
                )
            },
        )
        self.entries = self.nt_dir / "entries" / "fixture.yaml"

    def run_cli(self, *args: str, env: dict[str, str] | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.tool / "cli.py"), *args],
            capture_output=True,
            text=True,
            env=env,
            cwd=cwd or self.root,
        )

    def cli_sandbox(self, subcommand: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return self.run_cli(
            subcommand,
            "--sandbox",
            self.sandbox_name,
            "--anki-app",
            str(self.app),
            *args,
            env=env,
        )

    def state(self, collection_path: Path | None = None) -> dict:
        from anki.collection import Collection

        col = Collection(str(collection_path or self.collection))
        try:
            notes = {}
            for nid in col.db.list("select id from notes order by id"):
                note = col.get_note(nid)
                model = col.models.get(note.mid)
                cards = []
                for cid in sorted(col.card_ids_of_note(nid)):
                    card = col.get_card(cid)
                    cards.append(
                        {
                            "id": cid,
                            "did": card.did,
                            "deck": col.decks.get(card.did)["name"],
                            "ord": card.ord,
                            "type": card.type,
                            "queue": card.queue,
                            "due": card.due,
                            "ivl": card.ivl,
                        }
                    )
                notes[(model["name"], note.fields[0])] = {
                    "id": nid,
                    "guid": note.guid,
                    "fields": list(note.fields),
                    "tags": sorted(note.tags),
                    "cards": cards,
                }
            return {
                "notes": notes,
                "decks": {d["name"]: {"id": d["id"], "dyn": d["dyn"]} for d in col.decks.all()},
                "models": {
                    m["name"]: {
                        "fields": [f["name"] for f in m["flds"]],
                        "templates": [{k: t[k] for k in ("name", "qfmt", "afmt")} for t in m["tmpls"]],
                        "css": m["css"],
                    }
                    for m in col.models.all()
                },
                "revlog": col.db.all("select * from revlog order by id"),
            }
        finally:
            col.close()


class SandboxAndPrerequisiteTests(HeadlessCLITestBase):
    def test_sandbox_create_human_and_json_and_version_guards(self) -> None:
        human = self.run_cli("sandbox", "create", "--anki-app", str(self.app))
        self.assertEqual(human.returncode, 0, human.stderr)
        self.assertIn("Headless Import: sandbox create", human.stdout)
        self.assertIn("sandbox-", human.stdout)

        missing = self.run_cli("sandbox", "create", "--anki-app", str(self.root / "NoAnki.app"))
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("cannot be inspected", missing.stderr)

        mismatch_app = _make_fake_app(self.root / "old", "25.02.0")
        mismatch = self.run_cli("sandbox", "create", "--anki-app", str(mismatch_app), "--json")
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertEqual(mismatch.stdout, "")
        err = json.loads(mismatch.stderr)
        self.assertIn("version mismatch", err["error"].lower())

    def test_schema_version_and_sandbox_path_guards(self) -> None:
        bad_path = self.run_cli("notes", "--sandbox", "../escape", "--anki-app", str(self.app), "--note-type", "Headless_Preview_Fixture")
        self.assertNotEqual(bad_path.returncode, 0)
        self.assertIn("sandbox-*", bad_path.stderr)

        # Mutate schema version to 17 on a separate sandbox and verify rejection BEFORE Anki opens it.
        res = self.run_cli("sandbox", "create", "--anki-app", str(self.app), "--json")
        other = json.loads(res.stdout)
        db = sqlite3.connect(other["collection"])
        try:
            db.execute("update col set ver = 17")
            db.commit()
        finally:
            db.close()
        rejected = self.run_cli(
            "notes", "--sandbox", other["sandbox"], "--anki-app", str(self.app), "--note-type", "Headless_Preview_Fixture"
        )
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("schema version", rejected.stderr.lower())


class NotesAndAutoDeckTests(HeadlessCLITestBase):
    def test_terraform_style_dry_run_then_approve_and_idempotency(self) -> None:
        before = self.state()
        dry = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--json")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        report = json.loads(dry.stdout)
        self.assertEqual(report["mode"], "dry_run")
        self.assertTrue(report["rehearsal_verified"])
        self.assertFalse(report["persistence_verified"])
        self.assertEqual(self.state(), before)

        # Apply with boolean --approve (no token, no --approve-deck-links).
        applied = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve", "--json")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        app_report = json.loads(applied.stdout)
        self.assertEqual(app_report["mode"], "apply")
        self.assertTrue(app_report["persistence_verified"])

        after = self.state()
        key = ("Headless_Preview_Fixture", "001_0001")
        self.assertEqual(after["notes"][key]["fields"], ["001_0001", "Changed", ""])
        self.assertEqual(after["notes"][key]["tags"], ["REPO_DELETE"])
        # Existing Card retains its original Deck (Preview Sandbox::Source) and review history!
        self.assertEqual(after["notes"][key]["cards"][0]["deck"], "Preview Sandbox::Source")
        self.assertEqual(after["revlog"], before["revlog"])
        self.assertEqual(after["notes"][key]["id"], before["notes"][key]["id"])
        self.assertEqual(after["notes"][key]["guid"], before["notes"][key]["guid"])

        # Second run is a clean no-op.
        second = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve", "--json")
        self.assertEqual(second.returncode, 0, second.stderr)
        second_report = json.loads(second.stdout)
        self.assertEqual([n["action"] for n in second_report["notes"]], ["unchanged"])

    def test_automatic_deck_creation_hierarchy_and_idempotency(self) -> None:
        # Ticket 09: missing normal Deck + parent hierarchy planned in dry-run, created on --approve.
        new_file = self.nt_dir / "entries" / "new_deck.yaml"
        new_file.write_text(
            "notetype: Headless_Preview_Fixture\n"
            "deck: Brand New::Nested::Leaf\n"
            "entries:\n"
            '  - CustomID: "002_0001"\n'
            '    Text: "Fresh note"\n'
            '    Extra: "Conditional side"\n'
            '    Tags: "tag_a"\n',
            encoding="utf-8",
        )
        before = self.state()
        dry = self.cli_sandbox("notes", "--file", str(new_file), "--json")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        dry_report = json.loads(dry.stdout)
        self.assertEqual(dry_report["decks"][0]["action"], "create")
        self.assertEqual(
            dry_report["decks"][0]["will_create"],
            ["Brand New", "Brand New::Nested", "Brand New::Nested::Leaf"],
        )
        # Dry-run MUST NOT create Decks in source Collection.
        self.assertNotIn("Brand New::Nested::Leaf", self.state()["decks"])
        self.assertEqual(self.state(), before)

        applied = self.cli_sandbox("notes", "--file", str(new_file), "--approve", "--json")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        after = self.state()
        self.assertIn("Brand New", after["decks"])
        self.assertIn("Brand New::Nested", after["decks"])
        self.assertIn("Brand New::Nested::Leaf", after["decks"])
        self.assertEqual(after["decks"]["Brand New::Nested::Leaf"]["dyn"], 0)
        created_id = after["decks"]["Brand New::Nested::Leaf"]["id"]

        # Both Primary and Conditional Cards of the new Note land in the newly created Deck.
        key = ("Headless_Preview_Fixture", "002_0001")
        self.assertEqual(len(after["notes"][key]["cards"]), 2)
        self.assertTrue(all(c["did"] == created_id for c in after["notes"][key]["cards"]))

        # Second run reuses the exact same Deck ID with no duplicates.
        second = self.cli_sandbox("notes", "--file", str(new_file), "--approve", "--json")
        self.assertEqual(second.returncode, 0, second.stderr)
        sec_report = json.loads(second.stdout)
        self.assertEqual(sec_report["decks"][0]["action"], "existing")
        self.assertEqual(sec_report["decks"][0]["id"], created_id)
        self.assertEqual(self.state()["decks"]["Brand New::Nested::Leaf"]["id"], created_id)

    def test_single_file_and_deck_selection_still_checks_note_type_wide_duplicate_ids(self) -> None:
        other_file = self.nt_dir / "entries" / "second.yaml"
        other_file.write_text(
            "notetype: Headless_Preview_Fixture\n"
            "deck: Preview Sandbox::ExtraDeck\n"
            "entries:\n"
            '  - CustomID: "001_0002"\n'
            '    Text: "Second file note"\n'
            "    Extra: null\n"
            "    Tags: null\n",
            encoding="utf-8",
        )
        # Select ONLY second.yaml via --deck; fixture.yaml's 001_0001 must NOT be modified!
        applied = self.cli_sandbox("notes", "--deck", "Preview Sandbox::ExtraDeck", "--approve", "--json")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        after = self.state()
        self.assertIn(("Headless_Preview_Fixture", "001_0002"), after["notes"])
        self.assertEqual(after["notes"][("Headless_Preview_Fixture", "001_0001")]["fields"][1], "Existing <b>synthetic</b> content")

        # Now introduce a duplicate ID in fixture.yaml and run --file second.yaml: MUST fail!
        other_file.write_text(
            "notetype: Headless_Preview_Fixture\n"
            "deck: Preview Sandbox::ExtraDeck\n"
            "entries:\n"
            '  - CustomID: "001_0001"\n'
            '    Text: "Colliding ID"\n'
            "    Extra: null\n"
            "    Tags: null\n",
            encoding="utf-8",
        )
        rejected = self.cli_sandbox("notes", "--file", str(other_file))
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("duplicate stable ID", rejected.stderr)

    def test_notes_refuses_missing_note_type_and_does_not_mutate_templates(self) -> None:
        _write_fixture_note_type(
            self.root,
            name="Brand_New_Note_Type",
            entries_files={
                "deck.yaml": (
                    "notetype: Brand_New_Note_Type\n"
                    "deck: Preview Sandbox::Target\n"
                    "entries:\n"
                    '  - CustomID: "bn_001"\n'
                    '    Text: "Hello"\n'
                    "    Extra: null\n"
                    "    Tags: null\n"
                )
            },
        )
        rejected = self.cli_sandbox("notes", "--note-type", "Brand_New_Note_Type")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("note-types", rejected.stderr)

        # Modify style.css in repo; `notes` must NOT silently mutate Collection CSS!
        (self.nt_dir / "style.css").write_text(".card { color: red; }\n", encoding="utf-8")
        applied = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve", "--json")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertNotIn("color: red", self.state()["models"]["Headless_Preview_Fixture"]["css"])

    def test_filtered_parent_deck_and_filtered_source_card_rejected(self) -> None:
        from anki.collection import Collection

        col = Collection(str(self.collection))
        try:
            dyn_id = col.decks.new_filtered("FilteredRoot")
            card_id = col.card_ids_of_note(self.sandbox["baseline"]["note_id"])[0]
            col.db.execute("update cards set odid = did, did = ? where id = ?", dyn_id, card_id)
        finally:
            col.close()

        # Filtered source Card rejected.
        res = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Filtered source Card", res.stderr)

        # Creating a child Deck under FilteredRoot rejected.
        bad_deck_file = self.nt_dir / "entries" / "filtered_child.yaml"
        bad_deck_file.write_text(
            "notetype: Headless_Preview_Fixture\n"
            "deck: FilteredRoot::Child\n"
            "entries:\n"
            '  - CustomID: "009_0001"\n'
            '    Text: "Blocked"\n'
            "    Extra: null\n"
            "    Tags: null\n",
            encoding="utf-8",
        )
        res2 = self.cli_sandbox("notes", "--file", str(bad_deck_file))
        self.assertNotEqual(res2.returncode, 0)
        self.assertIn("filtered parent Deck", res2.stderr)

    def test_wal_inclusive_dry_run_never_touches_source_or_reads_csv(self) -> None:
        from anki.collection import Collection

        # Create a WAL file with a committed transaction on source.
        col = Collection(str(self.collection))
        try:
            col.db.execute("pragma journal_mode=wal")
            note = col.get_note(self.sandbox["baseline"]["note_id"])
            note["Text"] = "Committed via WAL"
            col.update_note(note)
        finally:
            col.close()

        csv_path = self.entries.with_suffix(".csv")
        csv_path.write_text("stale csv untouched\n", encoding="utf-8")
        injection = self.root / "csv_guard"
        injection.mkdir()
        (injection / "sitecustomize.py").write_text(
            "import os, sys\n"
            "def guard(event, args):\n"
            '    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)) '
            'and os.fsdecode(args[0]).lower().endswith(".csv"):\n'
            '        raise RuntimeError("CSV access during YAML workflow")\n'
            "sys.addaudithook(guard)\n",
            encoding="utf-8",
        )
        tmp_dir = self.root / "tmp_work"
        tmp_dir.mkdir()
        env = {**os.environ, "PYTHONPATH": str(injection), "TMPDIR": str(tmp_dir)}

        dry = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--json", env=env)
        self.assertEqual(dry.returncode, 0, dry.stderr)
        report = json.loads(dry.stdout)
        self.assertEqual(report["notes"][0]["fields"]["Text"]["before"], "Committed via WAL")
        # Disposable rehearsal copy cleaned up (only the empty lock file may remain in TMPDIR);
        # no CSV touched; no backup folders created.
        self.assertEqual(list(tmp_dir.glob("anki-rehearsal-*")), [])
        self.assertEqual(csv_path.read_text(encoding="utf-8"), "stale csv untouched\n")
        self.assertFalse(list(self.collection.parent.glob("before-*")))

    def test_html_list_and_unicode_normalization_and_media_checks(self) -> None:
        _write_fixture_note_type(
            self.root,
            name="Html_List_Fixture",
            fields=[("ID", True, None), ("Points", False, "html_list")],
            templates=[("Main", "{{ID}}", "{{Points}}")],
            entries_files={
                "items.yaml": (
                    "notetype: Html_List_Fixture\n"
                    "deck: Preview Sandbox::Target\n"
                    "entries:\n"
                    '  - ID: "hl_001"\n'
                    "    Points:\n"
                    '      - grammar: "〜わけだ"\n'
                    '        level: "N3"\n'
                    '        note: "Natural conclusion"\n'
                    '        contrast: "〜はずだ"\n'
                    '    Tags: ""\n'
                )
            },
        )
        nt_res = self.cli_sandbox("note-types", "--note-type", "Html_List_Fixture", "--approve", "--json")
        self.assertEqual(nt_res.returncode, 0, nt_res.stderr)
        apply_res = self.cli_sandbox("notes", "--note-type", "Html_List_Fixture", "--approve", "--json")
        self.assertEqual(apply_res.returncode, 0, apply_res.stderr)
        persisted = self.state()["notes"][("Html_List_Fixture", "hl_001")]["fields"][1]
        self.assertIn("<ul><li><b>〜わけだ</b> (N3)", persisted)
        self.assertIn("<em>Contrast:</em> 〜はずだ</li></ul>", persisted)

        # Missing media blocks before writes.
        self.entries.write_text(
            self.entries.read_text(encoding="utf-8").replace('Text: "Changed"', 'Text: "[sound:missing.mp3]"'),
            encoding="utf-8",
        )
        bad_media = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture")
        self.assertNotEqual(bad_media.returncode, 0)
        self.assertIn("missing.mp3", bad_media.stderr)

        # NFD ID converges cleanly when Collection normalize_note_text is enabled.
        decomposed = unicodedata.normalize("NFD", "がっこう")
        composed = unicodedata.normalize("NFC", "がっこう")
        self.entries.write_text(
            "notetype: Headless_Preview_Fixture\n"
            "deck: Preview Sandbox::Target\n"
            "entries:\n"
            f'  - CustomID: "{decomposed}"\n'
            '    Text: "School"\n'
            "    Extra: null\n"
            "    Tags: null\n",
            encoding="utf-8",
        )
        first = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve", "--json")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn(("Headless_Preview_Fixture", composed), self.state()["notes"])
        second = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve", "--json")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(json.loads(second.stdout)["notes"][0]["action"], "unchanged")


class NoteTypesTests(HeadlessCLITestBase):
    def test_create_missing_note_type_and_update_templates_discloses_unrelated_impact(self) -> None:
        # Update Front Template of Conditional so it generates a Card for BOTH managed and unrelated Notes!
        (self.nt_dir / "card-types" / "Conditional" / "front.html").write_text("{{Text}} (always)", encoding="utf-8")
        (self.nt_dir / "style.css").write_text(".card { font-size: 20px; }\n", encoding="utf-8")

        dry = self.cli_sandbox("note-types", "--note-type", "Headless_Preview_Fixture", "--json")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        rep = json.loads(dry.stdout)
        nt_rep = rep["note_types"][0]
        self.assertEqual(nt_rep["action"], "update")
        self.assertEqual(nt_rep["templates_changed"], ["Conditional"])
        self.assertTrue(nt_rep["styling_changed"])
        self.assertEqual(nt_rep["existing_managed_notes"], 1)
        self.assertEqual(nt_rep["existing_unrelated_notes"], 1)
        self.assertEqual(nt_rep["managed_new_cards"], 1)
        self.assertEqual(nt_rep["unrelated_new_cards"], 1)

        # Human output prominently warns about unrelated Notes.
        human = self.cli_sandbox("note-types", "--note-type", "Headless_Preview_Fixture")
        self.assertEqual(human.returncode, 0, human.stderr)
        self.assertIn("unrelated Note(s)", human.stdout)
        self.assertIn("--approve", human.stdout)

        # Apply and verify: existing Card of managed Note stays in Source, NEW Card lands in YAML Target!
        applied = self.cli_sandbox("note-types", "--note-type", "Headless_Preview_Fixture", "--approve", "--json")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        after = self.state()
        managed_cards = after["notes"][("Headless_Preview_Fixture", "001_0001")]["cards"]
        self.assertEqual(len(managed_cards), 2)
        self.assertEqual(managed_cards[0]["deck"], "Preview Sandbox::Source")
        self.assertEqual(managed_cards[1]["deck"], "Preview Sandbox::Target")
        self.assertEqual(after["models"]["Headless_Preview_Fixture"]["css"], ".card { font-size: 20px; }\n")

    def test_structural_mismatch_and_dynamic_template_media_rejected(self) -> None:
        # Dynamic template media rejected.
        (self.nt_dir / "card-types" / "Primary" / "front.html").write_text('<img src="{{Text}}">', encoding="utf-8")
        res = self.cli_sandbox("note-types", "--note-type", "Headless_Preview_Fixture")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Dynamic Template media", res.stderr)

        # Reordered fields rejected.
        _write_fixture_note_type(
            self.root,
            name="Headless_Preview_Fixture",
            fields=[("CustomID", True, None), ("Extra", False, None), ("Text", True, None)],
        )
        res2 = self.cli_sandbox("note-types", "--note-type", "Headless_Preview_Fixture")
        self.assertNotEqual(res2.returncode, 0)
        self.assertIn("schema mismatch", res2.stderr)


class DeleteAndCleanupTests(HeadlessCLITestBase):
    def test_collection_first_deletion_then_yaml_cleanup_and_empty_entries(self) -> None:
        # First apply the REPO_DELETE tag to Note 001_0001, plus add a second Note 001_0002 to keep.
        self.entries.write_text(
            "# Keep this header comment\n"
            "notetype: Headless_Preview_Fixture\n"
            "deck: Preview Sandbox::Source\n"
            "entries:\n"
            '  - CustomID: "001_0001"\n'
            '    Text: "Delete me"\n'
            "    Extra: null\n"
            '    Tags: "REPO_DELETE"\n'
            '  - CustomID: "001_0002"\n'
            '    Text: "Keep me"\n'
            "    Extra: null\n"
            '    Tags: "keep_tag"\n',
            encoding="utf-8",
        )
        self.assertEqual(self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve").returncode, 0)

        # Also tag the unrelated Note in Collection with REPO_DELETE — must be SKIPPED (not deleted)!
        from anki.collection import Collection

        col = Collection(str(self.collection))
        try:
            unrel = col.get_note(self.sandbox["baseline"]["unrelated_note_id"])
            unrel.tags = ["REPO_DELETE"]
            col.update_note(unrel)
        finally:
            col.close()

        # Dry-run delete across parent hierarchy "Preview Sandbox": touches neither Collection nor YAML.
        yaml_before = self.entries.read_text(encoding="utf-8")
        state_before = self.state()
        dry = self.cli_sandbox("delete", "--deck", "Preview Sandbox", "--json")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        dry_rep = json.loads(dry.stdout)
        self.assertEqual(len(dry_rep["collection_deletion"]["candidates"]), 1)
        self.assertEqual(dry_rep["collection_deletion"]["candidates"][0]["id"], "001_0001")
        self.assertEqual(len(dry_rep["skipped_unmatched_collection_notes"]), 1)
        self.assertEqual(self.entries.read_text(encoding="utf-8"), yaml_before)
        self.assertEqual(self.state(), state_before)

        # Apply delete: removes 001_0001 from Collection, verifies, then removes ONLY 001_0001 from YAML!
        applied = self.cli_sandbox("delete", "--deck", "Preview Sandbox", "--approve", "--json")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        rep = json.loads(applied.stdout)
        self.assertTrue(rep["collection_deletion"]["verified"])
        self.assertTrue(rep["persistence_verified"])
        self.assertEqual(rep["yaml_cleanup"]["entries_removed"], [{"file": str(self.entries.resolve()), "id": "001_0001"}])

        after = self.state()
        self.assertNotIn(("Headless_Preview_Fixture", "001_0001"), after["notes"])
        self.assertIn(("Headless_Preview_Fixture", "001_0002"), after["notes"])
        self.assertIn(("Headless_Preview_Fixture", "unmanaged_0001"), after["notes"])

        # Header comment & 001_0002 preserved verbatim in YAML!
        yaml_after = self.entries.read_text(encoding="utf-8")
        self.assertIn("# Keep this header comment", yaml_after)
        self.assertNotIn("001_0001", yaml_after)
        self.assertIn("001_0002", yaml_after)

        # Now mark the LAST remaining entry 001_0002 with REPO_DELETE and delete it -> valid `entries: []`!
        self.entries.write_text(yaml_after.replace('Tags: "keep_tag"', 'Tags: "REPO_DELETE"'), encoding="utf-8")
        self.assertEqual(self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve").returncode, 0)
        del_last = self.cli_sandbox("delete", "--deck", "Preview Sandbox", "--approve", "--json")
        self.assertEqual(del_last.returncode, 0, del_last.stderr)
        self.assertIn("entries: []", self.entries.read_text(encoding="utf-8"))

        # Subsequent `notes` run accepts empty `entries: []` cleanly as 0-Note no-op!
        empty_run = self.cli_sandbox("notes", "--file", str(self.entries), "--json")
        self.assertEqual(empty_run.returncode, 0, empty_run.stderr)
        self.assertEqual(json.loads(empty_run.stdout)["notes"], [])

    def test_cross_deck_cards_blocked_unless_allowed(self) -> None:
        # Give 001_0001 a second Card in Target while Primary stays in Source.
        self.entries.write_text(
            "notetype: Headless_Preview_Fixture\n"
            "deck: Preview Sandbox::Target\n"
            "entries:\n"
            '  - CustomID: "001_0001"\n'
            '    Text: "Two cards"\n'
            '    Extra: "Generates conditional in Target"\n'
            '    Tags: "REPO_DELETE"\n',
            encoding="utf-8",
        )
        self.assertEqual(self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve").returncode, 0)

        # Selecting only Preview Sandbox::Source MUST block because Conditional Card lives in Target!
        blocked = self.cli_sandbox("delete", "--deck", "Preview Sandbox::Source")
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("--allow-cross-deck-cards", blocked.stderr)

        # Passing --allow-cross-deck-cards allows dry-run and delete.
        allowed = self.cli_sandbox(
            "delete", "--deck", "Preview Sandbox::Source", "--allow-cross-deck-cards", "--approve", "--json"
        )
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertNotIn(("Headless_Preview_Fixture", "001_0001"), self.state()["notes"])

    def test_interrupted_yaml_cleanup_never_recreates_and_retry_finishes_cleanly(self) -> None:
        # Tag 001_0001 with REPO_DELETE in Collection.
        self.assertEqual(self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve").returncode, 0)

        # Simulate a failure right during YAML atomic write (after Collection deletion succeeded!).
        injection = self.root / "fail_yaml"
        injection.mkdir()
        (injection / "sitecustomize.py").write_text(
            "import os\n"
            "_real_replace = os.replace\n"
            "def boom(src, dst):\n"
            '    if str(dst).endswith("fixture.yaml"):\n'
            '        raise OSError("Simulated disk failure during YAML cleanup")\n'
            "    return _real_replace(src, dst)\n"
            "os.replace = boom\n",
            encoding="utf-8",
        )
        env = {**os.environ, "PYTHONPATH": str(injection)}
        failed = self.cli_sandbox("delete", "--deck", "Preview Sandbox", "--approve", "--json", env=env)
        self.assertNotEqual(failed.returncode, 0)
        err = json.loads(failed.stderr)
        self.assertTrue(err["committed_progress"]["collection_deletion"]["verified"])
        self.assertEqual(err["committed_progress"]["yaml_cleanup"]["files_updated"], [])
        self.assertEqual(len(err["committed_progress"]["yaml_cleanup"]["files_pending"]), 1)
        # Collection Note IS gone, YAML still has 001_0001.
        self.assertNotIn(("Headless_Preview_Fixture", "001_0001"), self.state()["notes"])
        self.assertIn("001_0001", self.entries.read_text(encoding="utf-8"))

        # CRITICAL: Running `notes --approve` MUST NOT recreate the REPO_DELETE-tagged Note!
        notes_retry = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve", "--json")
        self.assertEqual(notes_retry.returncode, 0, notes_retry.stderr)
        self.assertEqual(json.loads(notes_retry.stdout)["notes"][0]["action"], "skipped_delete_tagged")
        self.assertNotIn(("Headless_Preview_Fixture", "001_0001"), self.state()["notes"])

        # Retrying `delete --approve` sees `already_deleted_in_collection` and finishes YAML cleanup!
        retry_del = self.cli_sandbox("delete", "--deck", "Preview Sandbox", "--approve", "--json")
        self.assertEqual(retry_del.returncode, 0, retry_del.stderr)
        rep = json.loads(retry_del.stdout)
        self.assertEqual(len(rep["yaml_cleanup"]["already_deleted_in_collection"]), 1)
        self.assertIn("entries: []", self.entries.read_text(encoding="utf-8"))


class ReportingAndProfileTests(HeadlessCLITestBase):
    def test_human_output_truncation_full_flag_and_json_contract(self) -> None:
        long_text = "日本語の長い文章テスト " + ("あ" * 100)
        self.entries.write_text(
            "notetype: Headless_Preview_Fixture\n"
            "deck: Preview Sandbox::Target\n"
            "entries:\n"
            '  - CustomID: "001_0001"\n'
            f'    Text: "{long_text}"\n'
            "    Extra: null\n"
            '    Tags: "new_tag"\n',
            encoding="utf-8",
        )
        human = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture")
        self.assertEqual(human.returncode, 0, human.stderr)
        self.assertIn("DRY-RUN", human.stdout)
        self.assertIn("...", human.stdout)
        self.assertNotIn(long_text, human.stdout)
        self.assertIn("--approve", human.stdout)

        full = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--full")
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertIn(long_text, full.stdout)

        # Pure JSON on error goes to stderr, stdout is empty.
        err_res = self.cli_sandbox("notes", "--note-type", "DoesNotExist", "--json")
        self.assertNotEqual(err_res.returncode, 0)
        self.assertEqual(err_res.stdout, "")
        parsed_err = json.loads(err_res.stderr)
        self.assertIn("error", parsed_err)
        self.assertIn("recovery", parsed_err)

    def test_profile_explicit_and_auto_opened_default_on_isolated_base_dir(self) -> None:
        # Build an isolated fake Anki2 base directory (NEVER touching user's real Anki2 folder).
        anki_base = self.root / "FakeAnki2"
        p1_dir = anki_base / "User 1"
        p2_dir = anki_base / "Japanese"
        shutil.copytree(self.collection.parent, p1_dir)
        shutil.copytree(self.collection.parent, p2_dir)
        # Remove sandbox manifest from fake profile dirs to prove Profile mode doesn't require sandbox manifest.
        (p1_dir / "manifest.json").unlink()
        (p2_dir / "manifest.json").unlink()

        # Multiple profiles + last_loaded_profile_name == "Japanese" -> auto-selects "Japanese"!
        _make_prefs21(anki_base, ["User 1", "Japanese"], last_loaded="Japanese")
        dry = self.run_cli(
            "notes",
            "--anki-app",
            str(self.app),
            "--anki-base",
            str(anki_base),
            "--note-type",
            "Headless_Preview_Fixture",
            "--json",
        )
        self.assertEqual(dry.returncode, 0, dry.stderr)
        rep = json.loads(dry.stdout)
        self.assertEqual(rep["target"]["kind"], "profile")
        self.assertEqual(rep["target"]["name"], "Japanese")
        self.assertTrue(rep["target"]["auto_selected"])

        # Apply to explicit --profile "User 1" leaves "Japanese" untouched and drops no dotfiles in profile dir!
        files_before = {p.name for p in p1_dir.iterdir() if p.name not in {"collection.anki2-wal", "collection.anki2-shm"}}
        applied = self.run_cli(
            "notes",
            "--profile",
            "User 1",
            "--anki-app",
            str(self.app),
            "--anki-base",
            str(anki_base),
            "--note-type",
            "Headless_Preview_Fixture",
            "--approve",
            "--json",
        )
        self.assertEqual(applied.returncode, 0, applied.stderr)
        files_after = {p.name for p in p1_dir.iterdir() if p.name not in {"collection.anki2-wal", "collection.anki2-shm"}}
        self.assertEqual(files_before, files_after)
        self.assertEqual(self.state(p1_dir / "collection.anki2")["notes"][("Headless_Preview_Fixture", "001_0001")]["fields"][1], "Changed")
        self.assertEqual(self.state(p2_dir / "collection.anki2")["notes"][("Headless_Preview_Fixture", "001_0001")]["fields"][1], "Existing <b>synthetic</b> content")

        # Ambiguous multiple profiles with no last_loaded_profile_name -> fails clearly!
        _make_prefs21(anki_base, ["User 1", "Japanese"], last_loaded=None)
        ambig = self.run_cli(
            "notes",
            "--anki-app",
            str(self.app),
            "--anki-base",
            str(anki_base),
            "--note-type",
            "Headless_Preview_Fixture",
        )
        self.assertNotEqual(ambig.returncode, 0)
        self.assertIn("--profile", ambig.stderr)

        # Single registered profile with last_loaded=None -> auto-selects that single profile!
        _make_prefs21(anki_base, ["User 1"], last_loaded=None)
        single = self.run_cli(
            "notes",
            "--anki-app",
            str(self.app),
            "--anki-base",
            str(anki_base),
            "--note-type",
            "Headless_Preview_Fixture",
            "--json",
        )
        self.assertEqual(single.returncode, 0, single.stderr)
        self.assertEqual(json.loads(single.stdout)["target"]["name"], "User 1")

        # Mutually exclusive --sandbox and --profile rejected.
        both = self.run_cli(
            "notes", "--sandbox", self.sandbox_name, "--profile", "User 1", "--note-type", "Headless_Preview_Fixture"
        )
        self.assertNotEqual(both.returncode, 0)

    def test_lock_contention_and_race_detection(self) -> None:
        lock_file = hi_targets._lock_path_for(self.collection)
        with lock_file.open("a") as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                blocked = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture")
                self.assertNotEqual(blocked.returncode, 0)
                self.assertIn("already running", blocked.stderr)
            finally:
                fcntl.flock(held, fcntl.LOCK_UN)

        # Concurrent source edit during rehearsal triggers TOCTOU race failure before target writes.
        injection = self.root / "race_hook"
        injection.mkdir()
        (injection / "sitecustomize.py").write_text(
            "import pathlib, shutil\n"
            "_real = shutil.copyfile\n"
            f"target_yaml = pathlib.Path({str(self.entries)!r})\n"
            "import sqlite3\n"
            "_real_connect = sqlite3.connect\n"
            "hits = {'n': 0}\n"
            "def hooked_connect(*a, **kw):\n"
            "    conn = _real_connect(*a, **kw)\n"
            "    if a and 'anki-rehearsal-' in str(a[0]):\n"
            "        hits['n'] += 1\n"
            "        if hits['n'] == 1:\n"
            "            target_yaml.write_text(target_yaml.read_text(encoding='utf-8') + '\\n# race edit\\n', encoding='utf-8')\n"
            "    return conn\n"
            "sqlite3.connect = hooked_connect\n",
            encoding="utf-8",
        )
        env = {**os.environ, "PYTHONPATH": str(injection)}
        raced = self.cli_sandbox("notes", "--note-type", "Headless_Preview_Fixture", "--approve", env=env)
        self.assertNotEqual(raced.returncode, 0)
        self.assertIn("changed during rehearsal", raced.stderr)


class RepositorySourceValidationTests(unittest.TestCase):
    def test_all_repository_note_types_validate_cleanly(self) -> None:
        names = hi_sources.discover_note_type_names(REPO_ROOT)
        self.assertGreaterEqual(len(names), 5)
        for name in names:
            source = hi_sources.load_note_type_source(REPO_ROOT / "note-types" / name)
            self.assertEqual(source["name"], name)
            self.assertTrue(source["fields"])
            self.assertTrue(source["templates"])

    def test_module_entrypoint_help(self) -> None:
        env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "tools")}
        res = subprocess.run(
            [sys.executable, "-m", "headless_import", "--help"],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        for sub in ("notes", "note-types", "delete", "sandbox"):
            self.assertIn(sub, res.stdout)


if __name__ == "__main__":
    unittest.main()
