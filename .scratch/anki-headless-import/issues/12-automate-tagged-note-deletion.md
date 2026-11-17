# 12: Automate tagged Note deletion followed by YAML entry removal

**Status:** needs-triage

**What to build:** Add a deletion operation under the proposed unified command interface (ticket 11; final syntax undecided). It selects Notes by a deletion tag and selected Decks, deletes those Notes from the Collection, and only afterward removes their corresponding repository YAML entries.

**Current gap:** Authors must apply a marker such as `REPO_DELETE`, manually delete the matching Notes in Anki Desktop, and then manually remove their YAML entries. Running application while deleted Notes remain in YAML can recreate them.

## Required sequence and outcomes

- [ ] Select candidates using the requested tag and Deck scope, and identify corresponding YAML entries using Note Type and stable first Field identity.
- [ ] Preview the exact Notes, all affected Cards, selected Deck scope, and proposed YAML removals before destructive application.
- [ ] During approved application, delete selected Notes and their Cards from the Collection first.
- [ ] Verify persisted Collection deletion before removing any corresponding YAML entry. Never remove an entry first or remove it when its Collection deletion failed or is unverified.
- [ ] Remove only YAML entries corresponding to verified deleted Notes; preserve other entries and source declarations.
- [ ] Report Collection deletion and YAML cleanup separately, including partial completion and recovery instructions.
- [ ] Prevent accidental recreation during an interrupted deletion/cleanup sequence; define safe retries rather than treating the two stores as an atomic transaction.
- [ ] Provide sandbox tests and Desktop inspection checkpoints for successful deletion, unchanged unrelated Notes, and failures between Collection deletion and YAML cleanup.

## Questions to resolve before implementation

- How do selected Decks determine Note eligibility when one Note has Cards in multiple Decks? Deleting a Note deletes all its Cards, including those outside the selected Decks; this impact must be explicit and safely approved.
- Is the tag configurable, or is `REPO_DELETE` the default? Are Deck selections exact names, hierarchies, or explicit sets?
- How should tagged Collection Notes without a unique repository match, duplicate source identities, or already-deleted Notes be handled?
- How should interrupted cleanup be tracked so retries can safely identify YAML entries whose Collection Notes were already deleted?
- How should cleanup handle a YAML file whose final entry is removed, given current source validation requires at least one entry?
- How should concurrent Collection/source changes, locks, destructive approval, and integration with normal application prevent stale deletion or recreation?

## Scope

Record now and discuss after the walkthrough. No deletion subcommand is implemented or executed by this ticket. Continue using tool-created sandbox Collections; this does not authorize personal-Collection access or media deletion. Coordinate final interface choices with ticket 11.

## Comments

- 2026-11-17: After manually deleting sandbox Note `001_0003`, the user requested automation as another subcommand: “the command deletes the notes with the tag from the selected decks, then remove the entries from the yaml file. the sequence matters.”
