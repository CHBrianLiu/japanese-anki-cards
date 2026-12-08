# 01: Extract JLPT N4 + N3 Syllabus and Assign Stable IDs

**What to build:** A small extractor script that reads `japanesejlpt.com/sitemap.xml` (syllabus metadata only — never page bodies) and produces `.scratch/jlpt-grammar/syllabus.yaml` containing all 146 N4 (ch. 1–20) and 168 N3 (ch. 1–25) grammar points with permanent `GrammarID` values.

**Blocked by:** None.

**Status:** resolved

## Acceptance Criteria

- [x] Extractor reads only syllabus/sitemap metadata (no page body sentences, translations, or explanations stored).
- [x] `.scratch/jlpt-grammar/syllabus.yaml` contains 146 N4 entries (chapters 1–20) and 168 N3 entries (chapters 1–25), total 314 entries.
- [x] Every entry records `grammar_id`, `level`, `chapter`, `order`, `label`, `slug`, `file`, and `deck`.
- [x] `grammar_id` follows `{FileIndex}_{Sequence}` (`001_0001`…`020_NNNN` for N4, `101_0001`…`125_NNNN` for N3), all unique strings.
- [x] Order matches the site's chapter and numbered order monotonically.

## Comments

- 2026-12-07: Implemented `.scratch/jlpt-grammar/extract_syllabus.py` and generated `.scratch/jlpt-grammar/syllabus.yaml` (146 N4 across 20 chapters + 168 N3 across 25 chapters = 314 entries). Cross-checked slugs 1:1 against `japanesejlpt.com/sitemap.xml` with zero discrepancies and zero body content stored.
