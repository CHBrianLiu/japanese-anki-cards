# Note Type: Japanese_Listening

## Overview

Practice understanding spoken Japanese before seeing its written form. Each Note
contains one short recorded utterance and its matching Japanese transcript. This
Note Type generates one meaning-first listening Card; it does not test dictation
or require an English translation.

Start with clear recordings, roughly 3–10 seconds long, whose vocabulary and
grammar you already understand in writing. Preserve spoken contractions in the
transcript and choose utterances that make sense without unseen context.

## Target Deck

`Japanese::Listening` is intended context. Each entry YAML file's `deck` is
authoritative for newly generated managed Cards in the default
[headless YAML workflow](../../tools/headless_import/README.md) (missing normal
Decks, including parent hierarchies, are created automatically on
`notes --approve`; updating existing Notes does not move their Cards). In the
optional CSV fallback, YAML `deck` supplies the generated CSV's `#deck` header.

## ID Strategy

User-defined stable identifier in the first Field, `ListeningID`.

- Prefix entry filenames with a three-digit file index, such as `001_practice.yaml`.
- Use `{FileIndex}_{Sequence}` IDs, such as `001_0001`. Never reuse or reassign IDs.
- IDs must be nonempty, quoted YAML strings: `ListeningID: "001_0001"`.
- The default headless CLI matches existing Notes by Note Type plus normalized
  `ListeningID`. For the optional CSV fallback, import with **Update existing
  notes where first field matches** and Note Type match scope.

## Fields

| # | Field Name | Purpose |
|---|---|---|
| 1 | `ListeningID` | Required stable identifier for repeatable imports. |
| 2 | `Audio` | Required recording reference, such as `[sound:japanese_listening__001_0001__audio.mp3]`. |
| 3 | `JapaneseSentence` | Required Japanese transcript matching the recording; back only. |
| 4 | `Reading` | Optional kana reading aid for the transcript; back only. |
| 5 | `Notes` | Optional Japanese explanations of meaning, vocabulary, grammar, or connected speech; back only. |
| 6 | `Source` | Optional attribution, episode, timestamp, or source URL; back only. |

Create the first six Fields in Anki in this order. The repository's seventh column,
`Tags`, is mapped to native tags by the generated `#tags column:7` header. Templates
would use `{{Tags}}` to display native tags; this Card Type does not display them.
There is no English translation Field.

Entry YAML `Tags` is native metadata. API import replaces the complete tag set;
absent, null, or empty values clear it. Entry YAML's `deck` is authoritative for
new managed Card placement; the target above describes intended scope.

## Card Types

1. **ListeningComprehension**: Audio and a listening instruction on the front;
   audio, Japanese transcript, and optional reading aid, Notes, and source on the back.
   The Front Template is conditional on `Audio` so Notes without audio do not
   generate this Card.

## Setup and Data Entry

1. Create or update the `Japanese_Listening` Note Type, its
   `ListeningComprehension` Card Type Templates, and shared `style.css` using
   the default [headless YAML workflow](../../tools/headless_import/README.md)
   (`note-types --note-type Japanese_Listening`, dry-run then `--approve` with
   Anki Desktop closed).
2. Author Notes in `entries/*.yaml`, using the Field order in `entries-config.yaml`.
   Each entry file must declare `notetype: Japanese_Listening`, a `deck` such as
   `Japanese::Listening`, and `entries`.
3. Store recordings in the project-root `media/` directory using
   `japanese_listening__{note-id}__audio.mp3` (or the actual audio extension).
   Store the full `[sound:filename]` reference in `Audio`, with only the basename
   and no `media/` path. Do not build sound references from filenames in Templates.
4. Copy referenced recordings into the Collection's flat `collection.media`
   directory, preserving filenames. Neither the headless CLI nor CSV import
   uploads or copies media (the headless CLI validates that referenced media
   exists in `collection.media`).
5. Preview and apply entry YAML edits with Anki Desktop closed using the default
   [headless YAML workflow](../../tools/headless_import/README.md) (`notes`,
   dry-run then `--approve`), then verify audio playback in Desktop.

The [CSV conversion workflow](../../tools/yaml_to_csv/README.md) remains
available as an optional fallback (note that CSV import does not install
Templates or styling and follows Desktop's own tag-import settings).

This directory initially contains configuration only: no actual Notes, recordings,
or generated CSV files are included.

To delete a Note, add `REPO_DELETE` in YAML `Tags`, sync the tag via
`notes --approve` (or tag in Anki), then run `delete` (dry-run, then `--approve`)
for Collection-first deletion and YAML cleanup. (If using the optional CSV
fallback, regenerate and import CSV, search for `tag:REPO_DELETE`, delete
matching Notes manually in Anki, then remove YAML entries and regenerate CSV.)

## Review and Grading

Listen and understand the utterance before revealing the answer. No typing or
exact translation is required. On the back, use the transcript to identify missed
sounds and listen again while following the text.

- **Again:** Missed or misunderstood the core meaning.
- **Hard:** Understood only after several listens or substantial effort.
- **Good:** Understood the core meaning, allowing minor missed details.
- **Easy:** Understood immediately and comfortably.

Grade comprehension before revealing the transcript, not recognition afterward.
If the meaning remains unclear after reading, clarify it and optionally record a
Japanese explanation in `Notes` before continuing reviews.
