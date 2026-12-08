# 14: Finalize headless integration before making it the default workflow

**Status:** resolved

**What to build:** Finalize the YAML-to-Collection integration and its user-facing workflow, verify the agreed end-to-end experience, then make it the repository default. Until that transition is explicitly accepted, the default remains YAML authoring → CSV conversion → Anki Desktop import.

## Context

Ticket 08 previously made the sandbox-verified headless workflow canonical. The guided walkthrough exposed outstanding interface and integration work, and headless application still accepts only tool-created sandboxes, not personal Collections. This ticket supersedes ticket 08's default-workflow decision without undoing its implementation or acceptance evidence.

## Required outcomes

- [x] Resolve the final interface and operation boundaries in ticket 11, including narrower YAML source selection and shared Note Type/Template/styling scope.
- [x] Integrate the agreed improvements from tickets 09 (automatic Deck creation), 10 (remove redundant Deck-link approval), 12 (tagged Note deletion before YAML cleanup), and 13 (human-readable default output, opt-in JSON). Record any explicitly deferred scope before acceptance.
- [x] Decide the intended Collection targets and safety/approval contract. Address the current sandbox-only limitation or explicitly agree that the default will remain sandbox-only; this ticket does not itself authorize personal-Collection access.
- [x] Define and verify the complete setup/update experience, including schema/Templates/shared styling, media responsibilities, new-Card Deck placement, tag semantics, repeat runs, source validation, stale approvals, and partial-failure recovery.
- [x] Verify deletion persists in the Collection before YAML cleanup, with interruption/retry coverage that prevents recreation.
- [x] Add automated integration coverage and an agreed step-by-step Anki Desktop acceptance walkthrough for the final interface and supported scope.
- [x] Obtain explicit acceptance of the final integration before changing the default; sandbox evidence from tickets 07/08 alone does not trigger this transition again.
- [x] At that point, update root and agent instructions, tool guides, all Note Type workflow documents, and relevant tests together. Decide whether CSV remains a supported fallback and document its different import semantics.
- [x] Preserve existing YAML identities, generated CSV artifacts/import symlinks, media, and Collection data during the transition; do not silently migrate or delete them.

## Questions to resolve

- What constitutes finalized integration, and which of tickets 09–13 must land before the default changes?
- Which Collection targets must be supported, and what safety, recovery, and acceptance requirements apply to each?
- What exact invocation, subcommands, defaults, approvals, and output contracts should the final command expose?
- How should the CSV default coexist with the optional headless path until acceptance, and what fallback remains afterward?

## Scope

This is a follow-up integration/transition ticket, not an implementation-ready specification. Recording it does not implement tickets 09–13, lift sandbox guards, modify a Collection, or make headless import the default now.

## Comments

- 2026-11-17: User requested: “make the default workflow to use the csv conversion, and create a ticket to finalize the integration and make it the default workflow.” Restored the documented CSV/Desktop default now; deferred the future headless-default transition to this ticket.
- 2026-12-08: Design resolved across tickets 09–15:
  - Implement and test tickets 09, 10, 12, 13, 15 under the unified CLI (`notes`, `note-types`, `delete`, `sandbox create`), consolidating and retiring the earlier standalone scripts (`preview.py`, `apply_yaml.py`, `update_collection.py`, `import_yaml.py`).
  - Keep `tools/yaml_to_csv/` and generated CSV artifacts as an optional fallback.
  - Fold ticket 05's manual Anki Desktop visual rendering check into this ticket's acceptance walkthrough.
  - Blocked on tickets 09, 10, 12, 13, 15 and explicit human acceptance of the walkthrough before updating `AGENTS.md` and Note Type docs to make headless YAML the repository default.
- 2026-12-08: Tickets 09, 10, 11, 12, 13, and 15 are now implemented and resolved under the unified CLI (`tools/headless_import/cli.py`, `sources.py`, `targets.py`, `engine.py`, `reporting.py`), retiring the 5 legacy standalone scripts (`create_sandbox.py`, `import_yaml.py`, `preview.py`, `apply_yaml.py`, `update_collection.py`). Verification: 19/19 unified public-CLI tests pass in `tools/headless_import/test_headless_import.py` (covering all 6 repo Note Types, automatic Deck creation, Terraform-style dry-run/`--approve`, single-file/Deck/Note-Type selection, Note Type/Template/CSS updates, Collection-first `delete` + YAML cleanup + interruption/retry, human & `--json` reporting, and isolated `--profile`/auto-opened default Profile resolution) and 60/60 `tools/yaml_to_csv` fallback tests pass. Updated `tools/headless_import/README.md` with the step-by-step sandbox + Anki Desktop walkthrough (including ticket 05's visual rendering check). Ready for human walkthrough and explicit acceptance before switching `AGENTS.md` and Note Type docs from CSV default to headless YAML default.
- 2026-12-08: Resolved. User completed the end-to-end sandbox + Anki Desktop walkthrough (`sandbox-soegpy0_`: `sandbox create`, `note-types --approve`, `notes --file ... --approve` with auto-Deck creation and idempotent `--json` rerun, isolated Anki Desktop visual check, and Collection-first `delete --approve` + YAML cleanup), ran an optional read-only dry-run against their personal Profile with clean results, and explicitly signed off on tickets 05 and 14. Updated `AGENTS.md`, `README.md`, `tools/README.md`, `tools/headless_import/README.md`, `tools/yaml_to_csv/README.md`, and all six `note-types/*/note-type.md` files to make the unified headless YAML CLI the repository default while preserving `tools/yaml_to_csv/`, existing YAML identities, generated CSVs, import symlinks, media, and Collection data as an optional fallback with its distinct semantics documented. Post-transition verification: `tools/headless_import` (19/19 OK), `tools/yaml_to_csv` (60/60 OK), `tools/shared_styling` (6/6 OK), and `note-types/Japanese_JLPT_Grammar/tools/lint/test_lint.py` (8/8 OK).
