# 04: Pilot Chapter — Author, Review, and Lint N4 Ch. 1 (`001_n4_ch01.yaml`)

**What to build:** Complete original Notes for N4 Chapter 1 (`note-types/Japanese_JLPT_Grammar/entries/001_n4_ch01.yaml`) and its generated CSV, using only syllabus metadata and the approved `related-map.yaml`.

**Blocked by:** 02, 03

**Status:** resolved

## Acceptance Criteria

- [x] All Chapter 1 grammar points (8 Notes: `001_0001`–`001_0008`) authored with 4+ original examples each, full-span `<b>` highlights, verified Anki furigana, natural English translations, and `Notes` left empty.
- [x] Independent reviewer agent checks naturalness, grammar accuracy, N4 vocabulary fit, highlight span, furigana, translations, and Related accuracy (all 7 blocking items + minor wording polish fixed).
- [x] `tools/jlpt_grammar_lint/lint.py` passes with zero errors (including Anki native render check).
- [x] CSV regenerated via `tools/yaml_to_csv/yaml_to_csv.py --file note-types/Japanese_JLPT_Grammar/entries/001_n4_ch01.yaml`.
- [x] **Exit gate:** User accepted pilot format (`Related_*` YAML arrays) and approved proceeding to batch authoring; `needs_review` removed from `001_n4_ch01.yaml` and CSV regenerated.

## Comments

- 2026-12-07: Authored all 8 N4 Chapter 1 Notes in `note-types/Japanese_JLPT_Grammar/entries/001_n4_ch01.yaml` (with provisional Related fields since ticket 02 is postponed). Independent reviewer caught 7 blocking issues (raw `[reading]` brackets in `Formation`/`Related_*`, `と知っていますか` in `001_0005` Ex4, Production ambiguity in `001_0007` Ex1–3, highlight/naturalness in `001_0006` Ex4) — all resolved and added raw-furigana-in-non-furigana-fields rule to `tools/jlpt_grammar_lint/lint.py`. Re-ran `lint.py --require-anki-render` (0 errors, 0 warnings), `test_lint.py` (8/8), `yaml_to_csv.py` (8 entries -> CSV + root symlink), and `test_yaml_to_csv.py` (57/57). Ready for user Card review.
- 2026-12-07: User approved proceeding; removed `needs_review` tag from `001_n4_ch01.yaml` and regenerated `001_n4_ch01.csv`.
