# 02: Build and Validate Cross-Level Relationship Map

**What to build:** `.scratch/jlpt-grammar/related-map.yaml` mapping `similar`, `opposite`, and `look_alike` relationships across all 314 grammar points (allowing explicit N5/N2/N1 external targets where pedagogically valuable), verified by automated reciprocity and target-validity checks.

**Blocked by:** 01

**Status:** needs-info

## Acceptance Criteria

- [ ] Covers all 314 `grammar_id` entries from `.scratch/jlpt-grammar/syllabus.yaml`.
- [ ] Categorizes relationships into `similar`, `opposite`, and `look_alike` with concise distinctions (and short contrast intent for `look_alike`).
- [ ] Internal N4/N3 targets reference valid `grammar_id`s and pass strict symmetry/reciprocity checks (if A links to B, B links to A in the same category).
- [ ] External targets (N5/N2/N1) explicitly declare `level` and `label`.
- [ ] Automated check (`tools/jlpt_grammar_lint/lint.py --check-related-map`) passes with zero errors.
- [ ] **Exit gate:** User reviews and approves `related-map.yaml` before backfilling or standardizing Related Fields across all chapters.

## Comments

- 2026-12-07: Postponed per user request so we can move straight to the P4 pilot chapter (`001_n4_ch01.yaml`) and review real Cards first. The linter's `--check-related-map` validator is already implemented and tested for when this ticket resumes.
