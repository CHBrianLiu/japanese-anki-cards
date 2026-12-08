# 10: Use YAML deck as the source of truth without separate Deck-link approval

**Status:** resolved

**What to build:** Remove the requirement to pass `--approve-deck-links` in the canonical guarded YAML-to-Collection workflow. The top-level YAML `deck` declaration already specifies the requested Deck and must be treated as the source of truth, without a second approval flag.

**Current gap:** Approved application requires both the overall preview approval token and a separate `--approve-deck-links` flag. The latter is redundant from the author's perspective.

## Required outcomes

- [x] Resolve requested Decks directly from each entry source's YAML `deck` declaration, without requiring `--approve-deck-links` or an additional manual mapping.
- [x] Keep requested and resolved Deck information visible in preview and retain overall application approval through the preview token.
- [x] Preserve stale-approval checks when YAML Deck declarations or relevant Collection state change after preview.
- [x] Preserve existing Card placement: YAML `deck` determines placement for newly generated managed Cards, not movement of existing Cards.
- [x] Retain Deck-name validation and filtered-Deck protections.
- [x] Update command guidance and public-command sandbox tests to demonstrate approved application without the separate flag.

## Scope

Record now and revisit after the walkthrough; do not implement during it. Coordinate with ticket 09 for missing-Deck creation. Removing this approval flag does not remove sandbox access guards, overall application approval, or shared Note Type ownership approval.

## Comments

- 2026-11-17: During the guided walkthrough, the user requested: “`--approve-deck-links` is unnecessary because `deck` field in the yaml already provides the information and should be seen as source of truth.”
- 2026-12-08: Design resolved. Remove `--approve-deck-links` completely (as well as `--approve-note-types` and manual approval tokens per ticket 15). YAML `deck` is the source of truth; preview shows requested/resolved/planned-create Decks, and `--approve` performs fresh rehearsal + lock-time race validation before mutating.
- 2026-12-08: Implemented in `tools/headless_import/cli.py` and `engine.py` (retired legacy `update_collection.py`). Removed `--approve-deck-links` and manual tokens per ticket 15 while keeping full disposable rehearsal and lock-time TOCTOU race checks. Verified in `tools/headless_import/test_headless_import.py` (19/19 passing) and updated `tools/headless_import/README.md`.
