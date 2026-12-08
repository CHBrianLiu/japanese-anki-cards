# 03: Create `Japanese_JLPT_Grammar` Note Type, Templates, and Linter

**What to build:** The complete `note-types/Japanese_JLPT_Grammar/` directory (`note-type.md`, `style.css`, `entries/entries-config.yaml`, `card-types/Comprehension/*`, `card-types/Production/*`) plus `tools/jlpt_grammar_lint/` with automated unit tests and Anki rendering smoke checks.

**Blocked by:** 01

**Status:** resolved

## Acceptance Criteria

- [x] `note-types/Japanese_JLPT_Grammar/note-type.md` documents all 21 ordinary Fields, native `Tags` metadata, ID strategy, Target Decks, and Card Types.
- [x] `note-types/Japanese_JLPT_Grammar/entries/entries-config.yaml` matches `note-type.md` Field order plus legacy `Tags` column 22.
- [x] `Comprehension` and `Production` Templates implement hidden-on-front / shown-on-back furigana (`{{kanji:...}}` / `{{furigana:...}}`), daily rotation synced via `sessionStorage` + deterministic `(localDay + hash(GrammarID)) % count` fallback, and Production `<b>` blanking (`＿＿＿`).
- [x] Single shared `style.css` scopes Production-specific rules cleanly; both Card Types include `design.md`.
- [x] `tools/shared_styling/test_shared_styling.py` passes (including new rendering tests for `Japanese_JLPT_Grammar`).
- [x] `tools/jlpt_grammar_lint/` validates schema, furigana spacing rules, `<b>` spans, single-line HTML in `Related_*`, `related-map.yaml` reciprocity, and real Anki `Collection` rendering.
- [x] Templates accepted to proceed by user; visual verification in Anki Desktop remains part of Ticket 07.

## Comments

- 2026-12-07: Implemented `note-types/Japanese_JLPT_Grammar/` (schema, shared `style.css`, Comprehension + Production Templates & design docs, `entries-config.yaml`) and `tools/jlpt_grammar_lint/` (`lint.py`, `test_lint.py`, `README.md`). Verified: `test_lint.py` passes (8/8 including real Anki `Collection` furigana rendering); `test_shared_styling.py` passes (6/6 in headless Chrome). Ready for user verification in a throwaway Anki Profile.
- 2026-12-07: Added `format: html_list` YAML-array support for `Related_*` fields in `yaml_to_csv.py` and `headless_import/import_yaml.py`. User gave go-ahead to proceed to batch authoring.
