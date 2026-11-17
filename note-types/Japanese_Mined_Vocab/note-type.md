# Note Type: Japanese_Mined_Vocab

## Overview

This Note Type is designed for sentence-mining Japanese vocabulary. Each Note captures a word discovered in context, along with the sentence it was mined from, enabling two complementary Card Types: reading comprehension and active recall (production).

---

## Target Deck

Entry YAML's `deck` requests an approved existing normal Deck for new managed
Cards only; existing Cards stay in place without mismatch reporting. Select the
sandbox Collection separately. Current entries
target `Japanese::Vocabulary` and `Japanese::Tadoku::<title>` Decks.

---

## ID Strategy

**User-defined unique identifier in the first field (`VocabID`) using a namespaced index.**

- Each entry YAML file must be prefixed with a 3-digit index (e.g., `001_明日は遠足.yaml`).
- Each Note must have a stable ID following the format `{FileIndex}_{Sequence}` (e.g., `001_0001`, `001_0152`).
- The guarded YAML workflow matches by Note Type plus normalized `VocabID`. The optional CSV fallback uses "Update existing notes where first field matches".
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
It replaces the managed Note's complete tag set; absent, null, or empty values
mean no tags. `REPO_DELETE` remains a manual-deletion workflow marker, not an
instruction to delete a Note automatically. Templates can use the native special
field `{{Tags}}`.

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
- Validate, preview, and apply YAML using the [guarded sandbox workflow](../../tools/headless_import/README.md). CSV generation is an [optional fallback](../../tools/yaml_to_csv/README.md).
- For deletion, apply `REPO_DELETE` in YAML `Tags`, manually delete matching Notes in Anki, then remove their YAML entries only after cleanup. The linked guides also describe the optional CSV route.
