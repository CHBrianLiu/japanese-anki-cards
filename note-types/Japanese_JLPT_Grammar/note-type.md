# Note Type: Japanese_JLPT_Grammar

## Overview

This Note Type is designed for structured JLPT grammar study (N4 and N3). Each Note represents one canonical grammar point with a concise meaning, mechanical formation rule, nuanced explanation, 4–5 original example sentences with Anki furigana, and cross-level related grammar comparisons (`Similar`, `Opposite`, `Look-Alike`). Each Note generates two Cards (**Comprehension** and **Production**) whose front-side example rotates daily across the Note's filled examples.

---

## Target Decks

Entry YAML's `deck` is authoritative for newly generated managed Cards in the default [headless YAML workflow](../../tools/headless_import/README.md) (missing normal Decks, including parent hierarchies, are created automatically on `notes --approve`; updating existing Notes does not move their Cards). In the optional CSV fallback, YAML `deck` supplies the generated CSV's `#deck` header.

- N4 chapter files (`001_n4_ch01.yaml` … `020_n4_ch20.yaml`) target `Japanese::JLPT::N4::Grammar`.
- N3 chapter files (`101_n3_ch01.yaml` … `125_n3_ch25.yaml`) target `Japanese::JLPT::N3::Grammar`.

---

## ID Strategy

**User-defined unique identifier in the first field (`GrammarID`) using a namespaced chapter index.**

- Each entry YAML file is prefixed with a 3-digit file index:
  - N4 chapters 1–20: `001_n4_ch01.yaml` … `020_n4_ch20.yaml` (`001`–`020`)
  - N3 chapters 1–25: `101_n3_ch01.yaml` … `125_n3_ch25.yaml` (`101`–`125`)
- Each Note has a permanent stable ID following `{FileIndex}_{Sequence}` (e.g., `"001_0001"`, `"101_0001"`).
- The default headless CLI matches existing Notes by Note Type plus normalized `GrammarID`. For the optional CSV fallback, import with **"Update existing notes where first field matches"** and **Note Type** match scope to match on `GrammarID`.
- Never leave `GrammarID` empty. Never reuse or reassign an ID once assigned.
- Always double-quote `GrammarID` in YAML (e.g., `GrammarID: "001_0001"`).

---

## Fields

| # | Field Name | Purpose |
|---|---|---|
| 1 | `GrammarID` | Unique stable identifier for idempotent imports and daily rotation hashing (e.g., `"001_0001"`). |
| 2 | `GrammarPoint` | Canonical grammar point label (e.g., `～たびに`, `～うちに・～ないうちに`). |
| 3 | `Level` | JLPT level (`N4` or `N3`). |
| 4 | `Meaning` | Concise English gloss of the grammar point. |
| 5 | `Formation` | Mechanical connection rule (e.g., `V-dict / N + の + たびに`). |
| 6 | `Explanation` | 2–4 concise English sentences covering nuance, register, and restrictions. |
| 7 | `Example1` | Required Japanese example #1 with Anki furigana (`漢字[よみ]`) and `<b>...</b>` full tested span. |
| 8 | `Example1_Translation` | Required natural English translation of `Example1`. |
| 9 | `Example2` | Required Japanese example #2 with Anki furigana and `<b>...</b>` full tested span. |
| 10 | `Example2_Translation` | Required natural English translation of `Example2`. |
| 11 | `Example3` | Required Japanese example #3 with Anki furigana and `<b>...</b>` full tested span. |
| 12 | `Example3_Translation` | Required natural English translation of `Example3`. |
| 13 | `Example4` | Required Japanese example #4 with Anki furigana and `<b>...</b>` full tested span. |
| 14 | `Example4_Translation` | Required natural English translation of `Example4`. |
| 15 | `Example5` | Optional 5th Japanese example (if filled, `Example5_Translation` must also be filled). |
| 16 | `Example5_Translation` | Optional English translation of `Example5` (paired with `Example5`). |
| 17 | `Related_Similar` | Optional list of near-synonyms across any JLPT level (`{grammar, level, note}` YAML array, rendered to HTML `<ul>` on CSV export). |
| 18 | `Related_Opposite` | Optional list of opposites/contrasts across any JLPT level (`{grammar, level, note}` YAML array, rendered to HTML `<ul>` on CSV export). |
| 19 | `Related_LookAlike` | Optional list of form look-alikes across any JLPT level (`{grammar, level, note, contrast}` YAML array, rendered to HTML `<ul>` on CSV export). |
| 20 | `Notes` | Optional **user-owned** personal notes Field. Authored YAML leaves it empty; CSV re-import preservation must be verified before updating a Collection. |
| 21 | `SyllabusRef` | Traceability slug from the syllabus (e.g., `n3/tabi-ni`). |

### Native tags metadata

Entry YAML `Tags` is native Note metadata, not a 22nd ordinary Field. In the default headless CLI, managed native tags replace the complete tag set (absent, null, or empty values clear it); Desktop CSV import follows its own tag settings. Templates can reference `{{Tags}}`. The legacy CSV config retains `Tags` as column 22, mapped by `#tags column:22`; only columns 1–21 are ordinary Anki Fields. Recommended tags include `JLPT::N4` / `JLPT::N3`, chapter tags such as `JLPT::N4::ch01`, and `needs_review` while drafting. `REPO_DELETE` marks Notes for Collection-first deletion via `delete` (or manual deletion in the optional CSV fallback).

---

## Card Types

1. **Comprehension** — Read one daily-selected example sentence with furigana hidden (`{{kanji:ExampleN}}`) and the tested grammar span highlighted in `<b>`, then recall the grammar point's meaning, nuance, and formation.
2. **Production** — Given one daily-selected example sentence with furigana hidden (`{{kanji:ExampleN}}`), every `<b>` span blanked to `＿＿＿`, and that example's English translation as the meaning hint, actively recall the full tested grammar chunk in context.

Use the Front and Back Templates under each `card-types/` directory and the shared Note Type stylesheet `style.css` for both Card Types. Production-specific rules are scoped to its Template's `production` class, independent of Card Type order.

---

## Data Entry Rules

- Entry content is authored in `entries/*.yaml`. The sibling `entries-config.yaml` defines the ordinary Field order and legacy CSV columns.
- **Full tested span (`<b>...</b>`):** Every filled `ExampleN` must wrap the full tested answer span in `<b>...</b>` (e.g., `教室[きょうしつ]に<b>入[はい]ると</b>`), not only the abstract particle. Discontinuous patterns wrap each required part in its own `<b>...</b>`.
- **Anki furigana spacing:**
  - Place a single space immediately before `漢字[よみ]` when preceded by kana or punctuation (`この 写真[しゃしん]を`, `<b>お 菓子[かし]</b>`).
  - Never place a space immediately before `<b>` (`行[い]く<b>前[まえ]に</b>`) or before plain kana (`<b>冷[さ]めないうちに</b>`).
  - No space is needed immediately after `<b>` before a kanji token (`教室[きょうしつ]に<b>入[はい]ると</b>`).
- **Structured YAML arrays for Related Fields:** `Related_Similar`, `Related_Opposite`, and `Related_LookAlike` are configured with `format: html_list` in `entries-config.yaml`. Author them as YAML arrays of `{grammar, level, note}` objects (plus `contrast` for `Related_LookAlike`); both the default headless CLI (`tools/headless_import/cli.py`) and optional CSV fallback (`tools/yaml_to_csv/yaml_to_csv.py`) render them into single-line `<ul><li>...</li></ul>` HTML automatically.
- **User-owned `Notes`:** Always leave `Notes:` empty in authored YAML files. Because the default headless CLI uses repository-wins replacement for all managed ordinary Fields (and CSV re-import also includes an empty `Notes` column), do not re-apply over existing Notes that contain personal content in `Notes` without checking the dry-run diff first.
- **Media & OS TTS:** This Note Type uses no media files (no images or recorded audio files). Both Back Templates render on-demand OS text-to-speech play buttons using Anki's built-in `{{tts ja_JP voices=Apple_Otoya_(Enhanced),Apple_Otoya:kanji:ExampleN}}` filter at default `1.0` speed (no TTS on Front Templates). Because Anki queues every `{{tts ...}}` tag on a Card side for automatic playback when autoplay is enabled, turn on **"Don't play audio automatically"** in the Deck Options preset for `Japanese::JLPT::N4::Grammar` and `Japanese::JLPT::N3::Grammar` so playback stays tap-to-play only.
- **Validation & Import workflow:** After each entry YAML edit, run `note-types/Japanese_JLPT_Grammar/tools/lint/lint.py` (see [linter README](tools/lint/README.md)), then preview and apply with Anki Desktop closed using the default [headless YAML workflow](../../tools/headless_import/README.md) (`note-types` for schema/Template/CSS changes, `notes` for entries). The [CSV conversion workflow](../../tools/yaml_to_csv/README.md) remains available as an optional fallback.
- **Deletion:** Add `REPO_DELETE` to YAML `Tags`, sync the tag via `notes --approve` (or tag in Anki), then run `delete` (dry-run, then `--approve`) for Collection-first deletion and YAML cleanup. (If using the optional CSV fallback, regenerate and import CSV, delete `tag:REPO_DELETE` manually in Anki, then remove the YAML entry and regenerate CSV.)

## Optional Desktop CSV import checklist

If using the optional [CSV fallback](../../tools/yaml_to_csv/README.md) instead of the default headless CLI, verify the following prerequisites before importing:

1. Check for existing `Japanese_JLPT_Grammar` Notes with matching `GrammarID` values. Matching by Note Type can update Notes across Decks; it does not move existing Cards. Check Card Type Deck overrides as well as the CSV's target Deck.
2. Verify the 21 ordered Fields, two Card Types, Front and Back Templates, and shared styling in Desktop. CSV import does not install Templates or styling, and Template/styling changes affect all Notes using this Note Type. Inspect representative Comprehension and Production Cards before bulk import.
3. In a disposable test Collection or with disposable test Notes, import and re-import a small CSV with the intended Field mappings and settings. Add personal content to `Notes` first and confirm it survives the update. If preservation is not demonstrated, do not re-import over Notes containing personal content.
4. In the same test, verify native tag behavior, including personal tags and removal of `needs_review` after acceptance. Desktop CSV import does not guarantee the same full-tag-replacement semantics as the default headless CLI.
5. Verify that re-import updates the intended Note without duplicates, preserves scheduling and existing Card placement, and creates new Cards in the intended Decks. Only after these checks should the chapter CSVs be imported via the [CSV fallback guide](../../tools/yaml_to_csv/README.md).
