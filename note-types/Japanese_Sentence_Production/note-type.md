# Note Type: Japanese_Sentence_Production

## Overview

Practice producing a Japanese sentence from an English prompt. The learner types
a response, reveals the reference answer, and grades their own recall. Alternative
valid translations are welcome; there is no automatic grading or exact-match check.

## Target Deck

`Japanese::Sentence Production` is intended context. Each entry YAML file's
`deck` declaration requests an approved existing normal Deck for new managed
Cards only. Existing Cards stay in place without mismatch reporting; select the
sandbox Collection separately.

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
- The guarded YAML workflow matches by Note Type plus normalized `SentenceID`.
  The optional CSV fallback uses **Update existing notes where first field matches**.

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

1. Author Notes in `entries/*.yaml`, using the Field order in `entries-config.yaml`.
2. Validate, preview, and apply YAML using the [guarded sandbox workflow](../../tools/headless_import/README.md).
   It uses the Front/Back Templates and shared `style.css`. CSV generation and
   Desktop import are an [optional fallback](../../tools/yaml_to_csv/README.md).

To delete a Note, apply `REPO_DELETE` in YAML `Tags`, search for `tag:REPO_DELETE`
and manually delete matching Notes in Anki. Remove YAML entries only after cleanup.
The linked guides also describe the optional CSV route.

Typed responses are temporary review state, not Note Fields. See the Card Type's
`design.md` for storage behavior and cross-client testing requirements.
