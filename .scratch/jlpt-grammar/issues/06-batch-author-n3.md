# 06: Batch Author N3 Chapters 1–25

**What to build:** Original Notes and generated CSVs for `101_n3_ch01.yaml` through `125_n3_ch25.yaml` (all 168 N3 grammar points).

**Blocked by:** 04

**Status:** in-progress

## Acceptance Criteria

- [x] First N3 chapter (`101_n3_ch01.yaml`) receives user spot-check alongside standard independent review and lint.
- [ ] Every chapter file follows the finalized style guide (≤N3 vocabulary fit) and approved `related-map.yaml`.
- [x] Each chapter passes independent reviewer check, `tools/jlpt_grammar_lint/lint.py`, and `tools/yaml_to_csv/yaml_to_csv.py`.
- [x] All 168 N3 syllabus entries are present with exact `GrammarID` and `SyllabusRef` alignment.
- [ ] `Notes` Field remains empty in all entries; `needs_review` tag applied until user spot-check acceptance.

## Comments

- 2026-12-07: Authored pilot `101_n3_ch01.yaml` (5 Notes), independently reviewed (5 blocking + 14 minor fixed), lint `0 errors, 0 warnings`, CSV generated. Awaiting user spot-check before authoring `102`–`125` (163 Notes).
- 2026-12-07: Continued after the interrupted batch. Reviewed the earlier drafts for Chapters 18–19, corrected a logical restatement and incomplete Production answer spans, and generated their CSVs. Chapter 20's previously reviewed and corrected draft now has a generated CSV. Chapter 21 has a generated CSV and fixes for one recoverable review finding and an awkward translation, but the earlier independent review was truncated in the available log; its other findings still need recovery or a fresh independent review. Chapters 22–25 are new drafts with generated CSVs and native-render lint passing; they still need independent review. All new Notes retain `needs_review`. Verified 314 unique syllabus IDs across 45 YAML files and 45 CSVs, with matching labels, slugs, Decks, headers, column counts and row IDs.
- 2026-12-07: Independent reviewers completed a fresh review of Chapters 21–25; applied their actionable corrections and regenerated those CSVs. Chapter 21's reviewer confirmed the fixes; verification of Chapters 22–25 is in progress. A translation-only Production hint cannot always distinguish near-synonyms such as ～ずに and ～ないで; no artificial register label was added to the natural translations. All new Notes retain `needs_review`. Full native-render lint passed with zero errors and warnings; the linter's 8 tests and converter's 60 tests passed.
- 2026-12-07: Reviewers confirmed the Chapter 22–25 corrections with no remaining blocking findings. Refined one translation in Chapter 24 after confirmation; its CSV was regenerated.
