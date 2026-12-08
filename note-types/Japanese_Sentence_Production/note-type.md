# Note Type: Japanese_Sentence_Production

## Overview

Practice producing a Japanese sentence from an English prompt. The learner types
a response, reveals the reference answer, and grades their own recall. Alternative
valid translations are welcome; there is no automatic grading or exact-match check.

## Target Deck

`Japanese::Sentence Production` is intended context. Each entry YAML file's
`deck` is authoritative for newly generated managed Cards in the default
[headless YAML workflow](../../tools/headless_import/README.md) (missing normal
Decks, including parent hierarchies, are created automatically on
`notes --approve`; updating existing Notes does not move their Cards). In the
optional CSV fallback, YAML `deck` supplies the generated CSV's `#deck` header.

Source-specific subdecks:

- `Japanese::Sentence Production::出口日語N4文法` — grammar examples from
  `出口日語N4文法.md`, authored in `entries/002_deguchi_n4_grammar.yaml`.
- `Japanese::Sentence Production::布団の中から出たくない` — sentences mined from
  the song `布団の中から出たくない`, authored in `entries/003_futon_song.yaml`.

## ID Strategy

User-defined stable identifier in the first Field, `SentenceID`.

- Prefix entry filenames with a three-digit file index, such as `001_practice.yaml`.
- Use `{FileIndex}_{Sequence}` IDs, such as `001_0001`. Never reuse or reassign IDs.
- IDs must be nonempty, quoted YAML strings: `SentenceID: "001_0001"`.
- The default headless CLI matches existing Notes by Note Type plus normalized
  `SentenceID`. For the optional CSV fallback, import with **Update existing
  notes where first field matches** and Note Type match scope.

## Fields

| # | Field Name | Purpose |
|---|---|---|
| 1 | `SentenceID` | Required stable identifier for repeatable imports. |
| 2 | `EnglishSentence` | Required English sentence shown as the production prompt. |
| 3 | `JapaneseSentence` | Required reference Japanese sentence, revealed on the back. |
| 4 | `Notes` | Optional explanations or alternative translations, shown only on the back. |

Create the first four Fields in Anki in this order. The repository's fifth column,
`Tags`, is mapped to native tags by the generated `#tags column:5` header. Templates
would use `{{Tags}}` to display native tags; this Card Type does not display them.

Entry YAML `Tags` is native metadata. API import replaces the complete tag set;
absent, null, or empty values clear it. Entry YAML's `deck` is authoritative for
new managed Card placement; targets above describe intended scope.

## Card Types

1. **Production**: English prompt and Japanese text input on the front; English
   prompt, unchanged typed response, reference answer, and optional Notes on the back.

## Setup and Data Entry

1. Create or update this Note Type, its `Production` Card Type Templates, and
   shared `style.css` using the default
   [headless YAML workflow](../../tools/headless_import/README.md)
   (`note-types --note-type Japanese_Sentence_Production`, dry-run then
   `--approve` with Anki Desktop closed).
2. Author Notes in `entries/*.yaml`, using the Field order in `entries-config.yaml`.
3. Preview and apply entry YAML edits with Anki Desktop closed using the default
   [headless YAML workflow](../../tools/headless_import/README.md) (`notes`,
   dry-run then `--approve`).

The [CSV conversion workflow](../../tools/yaml_to_csv/README.md) remains
available as an optional fallback (note that CSV import does not install
Templates or styling and follows Desktop's own tag-import settings).

To delete a Note, add `REPO_DELETE` in YAML `Tags`, sync the tag via
`notes --approve` (or tag in Anki), then run `delete` (dry-run, then `--approve`)
for Collection-first deletion and YAML cleanup. (If using the optional CSV
fallback, regenerate and import CSV, search for `tag:REPO_DELETE`, delete
matching Notes manually in Anki, then remove YAML entries and regenerate CSV.)

Typed responses are temporary review state, not Note Fields. See the Card Type's
`design.md` for storage behavior and cross-client testing requirements.
