# 05: Batch Author N4 Chapters 2–20

**What to build:** Original Notes and generated CSVs for `002_n4_ch02.yaml` through `020_n4_ch20.yaml` (remaining 138 N4 grammar points).

**Blocked by:** 04

**Status:** ready-for-human

## Acceptance Criteria

- [x] Every chapter file follows the finalized style guide (with provisional per-Note `Related_*` YAML arrays while Ticket 02 is postponed).
- [x] Each chapter passes independent reviewer check, `tools/jlpt_grammar_lint/lint.py --require-anki-render`, and `tools/yaml_to_csv/yaml_to_csv.py`.
- [x] All 146 N4 syllabus entries are present with exact `GrammarID` and `SyllabusRef` alignment across `001_n4_ch01.yaml`–`020_n4_ch20.yaml`.
- [x] `Notes` Field remains empty in all entries; `needs_review` tag applied on `ch02`–`ch20` until user spot-check acceptance.

## Comments

- 2026-12-07: Completed authoring, independent review, fixes, Anki native render linting (`0 errors, 0 warnings`), and CSV + root symlink generation for all remaining 19 N4 chapters (`002_n4_ch02.yaml`–`020_n4_ch20.yaml`, 138 Notes; total 146 N4 Notes / 292 Cards across 20 chapters). Ready for user spot-check before removing `needs_review` tags.
