# 09: Create requested missing Decks automatically from YAML

**Status:** resolved

**What to build:** When an author adds a Note entry YAML file requesting a new Deck through its top-level `deck` value, the canonical guarded workflow must create that missing normal Deck automatically during approved application. The author must not need to create it manually in Anki Desktop.

**Current gap:** `update_collection.py` requires all requested Decks to exist and rejects missing Decks. Tickets 03–08 and the current feature spec explicitly exclude automatic Deck creation. This follow-up records the user's new requirement; it does not change the implemented behavior or authorize implementation during the walkthrough.

## Required outcomes

- [x] Continue reading the requested Deck name from YAML `deck`; the filename is not a Deck definition and no additional manual mapping file is required.
- [x] Reuse an existing compatible normal Deck when present; automatically create a missing requested normal Deck, including required hierarchy parents.
- [x] Show planned Deck creation in preview and rehearse it only on the disposable Collection copy. Preview must not create Decks in the selected source Collection.
- [x] Create the Deck during approved application and place newly generated managed Cards there, without a manual Desktop Deck-creation step.
- [x] Repeated application must reuse the same Deck rather than create duplicates.
- [x] Preserve existing Card placement and scheduling, unrelated Notes, and existing Deck settings. Retain invalid-name and filtered-Deck protections.
- [x] Update guidance and public-command sandbox tests, and provide a user-visible Desktop checkpoint showing the new Deck and its Cards.

## Decisions still needed

- Define how approval tokens and Deck-link approval represent a proposed Deck that does not yet have a source-Collection Deck ID, including stale-state handling if a same-name Deck appears before apply.
- Decide whether to add single-entry-file selection. Current application selects an entire Note Type and reads all its entry YAML files; the automatic-creation requirement alone does not request a new selection flag.

## Scope

Return to this requirement after the current walkthrough. No implementation now. Continue verification in dedicated sandbox Collections; this ticket does not authorize personal-Collection access, existing-Card movement, media upload/deletion, schema migration, automated Note/Card deletion, or sync.

## Comments

- 2026-11-17: During the guided walkthrough, the user clarified: “the workflow should create the deck automatically. in other words, the user should not have to create the deck by himself.” They requested recording the missing requirement in a file and revisiting it after the walkthrough.
- 2026-12-08: Design resolved. Integrated into the unified CLI `notes` subcommand with Terraform-style dry-run default and `--approve` (no manual token or `--approve-deck-links`, per tickets 10, 11, 15). Preview shows planned normal Deck creations (including parent hierarchies) and rehearses them only on the disposable copy; apply creates them automatically during approved runs and fails safely on concurrent race changes. No standalone `decks` subcommand is needed.
- 2026-12-08: Implemented in `tools/headless_import/engine.py` (`plan_decks`, `execute_decks`, `verify_decks_preserved`, `run_notes`) and exposed through `tools/headless_import/cli.py notes`. Verified via `test_automatic_deck_creation_hierarchy_and_idempotency` and `test_filtered_parent_deck_and_filtered_source_card_rejected` in `tools/headless_import/test_headless_import.py` (19/19 passing). Documented the Desktop visual checkpoint in `tools/headless_import/README.md` (executed by the user in ticket 14's acceptance walkthrough).
