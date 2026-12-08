# Tools

Shared tools that operate across Note Types:

- [YAML to CSV](yaml_to_csv/README.md) — default workflow: validate Note entry
  YAML, generate CSV files and root-level import symlinks, then import in Anki Desktop.
- [YAML-to-Collection workflow](headless_import/README.md) — optional sandbox-only
  path to validate, rehearse, and apply YAML directly; integration is not yet the default.
- [Shared styling checks](shared_styling/README.md) — verify Template
  Fields and render Card Types with their Note Type stylesheet.

## Note Type-specific tools

Tools tied to a single Note Type live under `note-types/{NoteTypeName}/tools/`:

- [JLPT grammar linter](../note-types/Japanese_JLPT_Grammar/tools/lint/README.md) —
  validate `Japanese_JLPT_Grammar` Note entries, syllabus alignment, furigana,
  and native Anki rendering.
