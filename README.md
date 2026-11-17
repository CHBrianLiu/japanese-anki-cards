# Japanese Anki Cards Repository

A collection of Anki cards for language learning.

## Workflow

The default workflow is **edit YAML → convert to CSV → import in Anki Desktop**.
YAML remains the source of truth; regenerate the relevant CSV after each entry edit:

```bash
tools/yaml_to_csv/.venv/bin/python tools/yaml_to_csv/yaml_to_csv.py --file path/to/entries/file.yaml
```

Follow the [CSV conversion and Desktop import guide](tools/yaml_to_csv/README.md).
Generated CSV files must not be hand-edited or assumed current.

The [guarded YAML-to-Collection workflow](tools/headless_import/README.md) remains
available for tool-created sandbox Collections only, with Anki Desktop closed.
[Ticket 14](.scratch/anki-headless-import/issues/14-finalize-headless-integration-and-default-workflow.md)
tracks finalizing that integration before making it the default workflow.
