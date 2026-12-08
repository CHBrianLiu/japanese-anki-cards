# Note Type: Japanese_Mined_Vocab

## Overview

This Note Type is designed for sentence-mining Japanese vocabulary. Each Note captures a word discovered in context, along with the sentence it was mined from, enabling two complementary Card Types: reading comprehension and active recall (production).

---

## Target Deck

Entry YAML's `deck` is authoritative for newly generated managed Cards in the
default [headless YAML workflow](../../tools/headless_import/README.md) (missing
normal Decks, including parent hierarchies, are created automatically on
`notes --approve`; updating existing Notes does not move their Cards). In the
optional CSV fallback, YAML `deck` supplies the generated CSV's `#deck` header.
Current entries target `Japanese::Vocabulary` and `Japanese::Tadoku::<title>` Decks.

---

## ID Strategy

**User-defined unique identifier in the first field (`VocabID`) using a namespaced index.**

- Each entry YAML file must be prefixed with a 3-digit index (e.g., `001_明日は遠足.yaml`).
- Each Note must have a stable ID following the format `{FileIndex}_{Sequence}` (e.g., `001_0001`, `001_0152`).
- The default headless CLI matches existing Notes by Note Type plus normalized `VocabID`. For the optional CSV fallback, import with "Update existing notes where first field matches" and Note Type match scope to match on `VocabID`.
- Never leave `VocabID` empty. Never reuse or reassign an ID once created.

---

## Fields

| # | Field Name            | Purpose                                                                                     |
|---|-----------------------|---------------------------------------------------------------------------------------------|
| 1 | `VocabID`             | Unique stable identifier for idempotent imports (e.g., `001_0152`).                         |
| 2 | `TargetWord`          | Dictionary form of the vocabulary word (e.g., `始まる`).                                   |
| 3 | `Reading`             | Kana reading or furigana (e.g., `はじまる`).                                                |
| 4 | `Meaning`             | Definition in the learner's native language (e.g., `to begin; to start`).                  |
| 5 | `Sentence`            | The mined Japanese sentence. The conjugated target word must be wrapped in `<b>` tags (e.g., `もう一時間めが<b>始まっています</b>。`). |
| 6 | `SentenceTranslation` | Full translation of the mined sentence into the learner's native language.                  |
| 7 | `Notes`               | Grammar nuances, kanji breakdowns, transitive/intransitive pairs, usage notes, etc.        |

### Native tags metadata

`Tags` in entry YAML is native Note metadata, **not an eighth ordinary Field**.
In the default headless CLI it replaces the complete native tag set; absent,
null, or empty values mean no tags. Review tag behavior separately for the
optional Desktop CSV fallback. `REPO_DELETE` marks Notes for Collection-first
deletion via `delete` (or manual deletion in the optional CSV fallback).
Templates can use the native special field `{{Tags}}`.

The legacy CSV configuration retains `Tags` as column 8, mapped by
`#tags column:8`. Its `fields` list describes that legacy import column layout;
only columns 1–7 correspond to ordinary Anki Fields.

---

## Card Types

1. **Comprehension** — Read the sentence in context; recognize and understand the bolded target word.
2. **Production** — Given the sentence with the target word blanked out and a native-language hint, recall the correct Japanese word.

Use the Front and Back Templates under each `card-types/` directory and the
shared Note Type stylesheet `style.css` for both Card Types. Production-specific
rules are scoped to its Template's `production` class, independent of order.

---

## Data Entry Rules

- Entry content is authored in `entries/*.yaml`. The sibling `entries-config.yaml` defines the ordinary Field order and legacy CSV columns.
- The conjugated form of the target word in `Sentence` must always be wrapped in `<b>...</b>`.
- `Tags` is optional native metadata. Use it for Anki tags and repository workflow markers.
- Do not reuse `VocabID` values. Increment sequentially using the file's namespace (e.g., `001_0001`, `001_0002`).
- `VocabID` values must be quoted strings in YAML, for example `VocabID: "001_0001"`.
- After each entry YAML edit, preview and apply directly with Anki Desktop closed using the default [headless YAML workflow](../../tools/headless_import/README.md) (`note-types` for schema/Template/CSS changes, `notes` for entries). The [CSV conversion workflow](../../tools/yaml_to_csv/README.md) remains available as an optional fallback.
- For deletion, add `REPO_DELETE` in YAML `Tags`, sync the tag via `notes --approve` (or tag in Anki), then run `delete` (dry-run, then `--approve`) for Collection-first deletion and YAML cleanup. (If using the optional CSV fallback, regenerate and import CSV, delete `tag:REPO_DELETE` manually in Anki, then remove the YAML entry and regenerate CSV.)
