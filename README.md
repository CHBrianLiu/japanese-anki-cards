# Japanese Anki Cards Repository

A collection of Anki cards for language learning.

## Workflow

Edit Note entries in YAML, then validate, preview, and apply them directly with
the [guarded YAML-to-Collection workflow](tools/headless_import/README.md).
The command currently supports only tool-created sandbox Collections and requires
Anki Desktop closed. CSV generation and [Desktop import](tools/yaml_to_csv/README.md)
remain optional fallback steps; existing CSV artifacts and import symlinks are retained.
