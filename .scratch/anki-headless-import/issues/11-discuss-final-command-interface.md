# 11: Discuss the final headless import command interface

**Status:** resolved

**Purpose:** Discuss and agree on the final user-facing command interface after the guided walkthrough. This is a discussion ticket, not an implementation-ready specification.

## User needs and initial direction

- Support applying Notes from a single selected entry YAML file rather than requiring selection of all entry sources belonging to a Note Type.
- Make the scope of each operation explicit, especially the distinction between entry updates and changes to Note Type schemas, shared styling, and Card Type Front/Back Templates.
- Consider a unified command with subcommands. The user's initial mental model is `python headless-import [subcommand]`; this is illustrative only, not a decided command name or invocation syntax.
- The user suggested separate operations for Decks, Note Types, and Templates. Their exact responsibilities and subcommand names remain open for discussion.

## Questions to resolve

- What entry-selection interface should support one YAML file, multiple files, or an entire Note Type? Is a Deck-oriented operation source-file selection, Collection Deck management, or something else?
- Which operations belong under the unified command, and what should their names and defaults be?
- How should entry-only application handle a missing or incompatible Note Type without silently changing shared schema, Templates, or styling?
- How should Note Type schema/shared styling and individual Card Type Template changes be scoped, previewed, and approved? Shared changes can affect Notes outside the selected entry file.
- How should preview, rehearsal, application approval, sandbox selection, and reporting work consistently across subcommands?
- How should automatic Deck creation (ticket 09) and removal of separate Deck-link approval (ticket 10) fit into the interface?
- What compatibility or transition guidance is needed for the existing script commands?

## Scope

Revisit after the walkthrough. Do not implement a CLI, choose final syntax, or split existing operations as part of recording this ticket. Existing workflow behavior remains unchanged.

## Comments

- 2026-11-17: The user asked whether updating a single Deck was supported, noting that the walkthrough selected an entire Note Type for a change in one YAML file. The current command reads all entry YAML files for each selected Note Type.
- 2026-11-17: After discussing narrower selection and shared-change concerns, the user requested only a ticket to discuss the final interface: “the image in my mind is a unified command, like `python headless-import [subcommand]` (not a final decision).”
- 2026-12-08: Design resolved with user:
  - Unified CLI entrypoint (`tools/headless_import/cli.py`, also runnable via `python -m headless_import`) with resource subcommands: `notes`, `note-types`, `delete`, and `sandbox create`.
  - Mutating subcommands (`notes`, `note-types`, `delete`) default to dry-run/rehearsal and apply with boolean `--approve` (Terraform-style, no copy-paste token; see ticket 15).
  - `notes` accepts repeatable `--file`, `--note-type`, and `--deck` selectors, always validates duplicate custom IDs across all YAML files of the affected Note Types, automatically creates missing normal Decks (ticket 09), and never silently mutates Note Types/Templates/CSS (errors point to `note-types`).
  - `note-types` manages Note Type creation, retained Card Type Templates, and shared `style.css` for `--note-type` selections, disclosing Note Type-wide impact on managed and unrelated Notes.
  - `delete` handles Collection-first tagged Note deletion followed by verified YAML cleanup (ticket 12).
  - Default human-readable reports with `--full` and opt-in `--json` (ticket 13).
  - Target selection supports `--sandbox <name>` and optional `--profile <name>` defaulting to Anki Desktop's auto-opened Profile (ticket 15).
  - Consolidate `tools/headless_import/` around this unified CLI and retire redundant standalone scripts (`preview.py`, `apply_yaml.py`, `update_collection.py`, `import_yaml.py`) once migrated and verified.
