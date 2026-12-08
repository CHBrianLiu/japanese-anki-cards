# JLPT Grammar Linter

Validates `note-types/Japanese_JLPT_Grammar/entries/*.yaml` files and `.scratch/jlpt-grammar/related-map.yaml`.

## Usage

Run with `tools/headless_import/.venv/bin/python` to enable both static validation and real Anki `Collection` native furigana render checks (`{{kanji:...}}` / `{{furigana:...}}`):

```bash
# Validate the relationship map (reciprocity + target validity)
tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/lint.py --check-related-map

# Lint a single chapter YAML file
tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/lint.py --file note-types/Japanese_JLPT_Grammar/entries/001_n4_ch01.yaml

# Lint all Japanese_JLPT_Grammar chapter YAML files
tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/lint.py
```

## Checks

- **Schema & syllabus alignment:** Verifies `notetype`, `deck`, quoted `GrammarID`, `Level`, `SyllabusRef`, required fields, paired optional `Example5`/`Example5_Translation`, and empty user-owned `Notes`.
- **Anki furigana & `<b>` rules:** Verifies balanced `<b>...</b>` spans, balanced kana `[reading]` brackets, no unannotated kanji, no space before `<b>` or plain kana, and required space before `漢字[よみ]` after kana or punctuation.
- **Related YAML arrays:** Validates structured `{grammar, level, note, contrast?}` arrays in `Related_Similar`, `Related_Opposite`, and `Related_LookAlike` (requiring `contrast` on `Related_LookAlike` and rejecting raw `漢字[よみ]` syntax in non-furigana fields).
- **Anki native render smoke check:** Renders every filled example through Anki's real `Collection` (`{{kanji:...}}` and `{{furigana:...}}`) to confirm clean `<ruby>` output with zero bracket remnants or stray spaces.
- **Relationship map check (`--check-related-map`):** Confirms full syllabus coverage, valid internal/external targets, `contrast` pairs on `look_alike`, and strict reciprocity across all internal N4/N3 links.

## Tests

```bash
tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/test_lint.py
```

The Production no-JavaScript fallback regression also requires local Chrome and
`pdftotext`. Set `CHROME_BIN` if Chrome is not at the macOS default path:

```bash
tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/test_production_fallback.py
```

This tests rendered synthetic Notes in Chrome, not an Anki Desktop or mobile client.
