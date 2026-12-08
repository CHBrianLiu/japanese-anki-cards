# Japanese Anki Cards Repository

A collection of Anki cards for language learning.

## Workflow

The default workflow is **edit YAML → preview & apply directly via the unified headless CLI** with Anki Desktop completely closed:

```bash
# Preview changes (dry-run by default; auto-selects Anki Desktop's default Profile, or pass --profile / --sandbox)
tools/headless_import/.venv/bin/python tools/headless_import/cli.py notes --file path/to/entries/file.yaml

# Apply once reviewed
tools/headless_import/.venv/bin/python tools/headless_import/cli.py notes --file path/to/entries/file.yaml --approve
```

Use `note-types` to create Note Types or update Templates/shared `style.css`, and `delete` for Collection-first `REPO_DELETE` cleanup. Follow the [Unified Headless YAML-to-Collection guide](tools/headless_import/README.md).

### Optional CSV Fallback

[CSV conversion and Anki Desktop import](tools/yaml_to_csv/README.md) remains available as an optional fallback. Existing generated CSV files and root `entries/` symlinks are preserved, must not be hand-edited, and should be regenerated before manual Desktop import:

```bash
tools/yaml_to_csv/.venv/bin/python tools/yaml_to_csv/yaml_to_csv.py --file path/to/entries/file.yaml
```

Note that Anki Desktop CSV import has different semantics from the headless CLI (it does not install Note Types/Templates/styling, does not automatically delete tagged Notes, and follows Desktop's own tag-import settings).
