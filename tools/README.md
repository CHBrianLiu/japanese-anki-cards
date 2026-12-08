# Tools

Shared tools that operate across Note Types:

- [Unified Headless YAML-to-Collection CLI](headless_import/README.md) — **default
  workflow**: preview (dry-run) and apply (`--approve`) Note Types, Templates,
  shared styling, YAML Note entries, automatic normal Deck creation, and
  Collection-first tagged Note deletion directly with Anki Desktop closed.
- [YAML to CSV](yaml_to_csv/README.md) — **optional fallback**: validate Note
  entry YAML, generate CSV files and root-level import symlinks, then import
  manually in Anki Desktop.
- [Shared styling checks](shared_styling/README.md) — verify Template
  Fields and render Card Types with their Note Type stylesheet.

## Note Type-specific tools

Tools tied to a single Note Type live under `note-types/{NoteTypeName}/tools/`:

- [JLPT grammar linter](../note-types/Japanese_JLPT_Grammar/tools/lint/README.md) —
  validate `Japanese_JLPT_Grammar` Note entries, syllabus alignment, furigana,
  and native Anki rendering.
