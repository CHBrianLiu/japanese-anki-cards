# 15: Terraform-style `--approve` and optional default Desktop Profile targeting

**Status:** resolved

**Blocked by:** 11 — Discuss the final headless import command interface (resolved).

**What to build:** Replace manual copy-paste approval tokens with a Terraform-style dry-run/apply UX across the unified CLI, and add optional `--profile` Collection targeting that defaults to Anki Desktop's auto-opened Profile when neither `--sandbox` nor `--profile` is passed.

## Agreed decisions (2026-12-08)

- **Terraform-style approval:**
  - Every mutating subcommand (`notes`, `note-types`, `delete`) defaults to dry-run (preview + disposable WAL-consistent rehearsal, zero target writes).
  - Passing `--approve` (boolean flag, no token string) rehearses the latest state on a disposable copy, verifies persistence/preservation on the copy, acquires locks, confirms the target database and source inputs did not change between rehearsal and native lock acquisition (TOCTOU race protection), and applies.
  - Drops manual approval tokens, `--approve-deck-links`, and `--approve-note-types`.
- **Target Collection resolution (`--sandbox` vs. optional `--profile`):**
  - `--sandbox <name>` and `--profile <name>` are mutually exclusive.
  - All automated tests, rehearsals, and walkthroughs continue to use `--sandbox <name>` or isolated temporary Anki base directories (`--anki-base` / test fixtures) and never access the user's real personal Collection.
  - When neither `--sandbox` nor `--profile` is supplied, resolve the Desktop Profile that Anki Desktop opens automatically on launch (inspecting Anki's `prefs21.db` global metadata `last_loaded_profile_name` / single-profile auto-open rule, verifying the Profile directory and `collection.anki2` exist, and failing clearly if no single auto-open Profile can be unambiguously determined).
  - Desktop Profile targets enforce the exact same safety guards: Anki Desktop completely closed, pinned Anki version match, schema version 18 check before Anki opens any copy, updater + native locks, disposable WAL-consistent rehearsal, lock-time race validation, no backup/restore side effects, and explicit committed-progress reporting on failure.

## Required outcomes

- [x] Mutating subcommands default to dry-run and apply with boolean `--approve` (no token required).
- [x] Apply runs internal disposable rehearsal and lock-time TOCTOU race check before writing to target.
- [x] Support `--sandbox <name>` and optional `--profile <name>` (mutually exclusive), defaulting to Anki Desktop's auto-opened Profile when neither is passed.
- [x] Reject ambiguous/missing Profile resolution (e.g., multiple Profiles with no valid `last_loaded_profile_name` / chooser required) with an actionable error.
- [x] Cover `--approve`, race detection, explicit `--profile`, and auto-opened default Profile resolution in isolated temporary-directory tests without ever touching the user's real Anki data folder.

## Comments

- 2026-12-08: Created during design resolution of tickets 09–14. User requested Terraform-style dry-run + boolean `--approve` (dropping redundant tokens) and optional `--profile` defaulting to the Profile opened automatically when launching Anki Desktop.
- 2026-12-08: Implemented in `tools/headless_import/targets.py` (`resolve_profile_target`, `_read_prefs21` with restricted unpickler, `collection_access`, temp-dir per-Collection lock keeping Profile dirs clean), `engine.py` (disposable WAL-consistent rehearsal + lock-time TOCTOU race checks on `--approve`), and `cli.py`. Verified via `test_terraform_style_dry_run_then_approve_and_idempotency`, `test_profile_explicit_and_auto_opened_default_on_isolated_base_dir`, and `test_lock_contention_and_race_detection` in `tools/headless_import/test_headless_import.py` (19/19 passing; zero access to real user Anki2 folder).
