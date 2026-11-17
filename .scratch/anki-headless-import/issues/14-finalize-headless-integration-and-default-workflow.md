# 14: Finalize headless integration before making it the default workflow

**Status:** needs-triage

**What to build:** Finalize the YAML-to-Collection integration and its user-facing workflow, verify the agreed end-to-end experience, then make it the repository default. Until that transition is explicitly accepted, the default remains YAML authoring → CSV conversion → Anki Desktop import.

## Context

Ticket 08 previously made the sandbox-verified headless workflow canonical. The guided walkthrough exposed outstanding interface and integration work, and headless application still accepts only tool-created sandboxes, not personal Collections. This ticket supersedes ticket 08's default-workflow decision without undoing its implementation or acceptance evidence.

## Required outcomes

- [ ] Resolve the final interface and operation boundaries in ticket 11, including narrower YAML source selection and shared Note Type/Template/styling scope.
- [ ] Integrate the agreed improvements from tickets 09 (automatic Deck creation), 10 (remove redundant Deck-link approval), 12 (tagged Note deletion before YAML cleanup), and 13 (human-readable default output, opt-in JSON). Record any explicitly deferred scope before acceptance.
- [ ] Decide the intended Collection targets and safety/approval contract. Address the current sandbox-only limitation or explicitly agree that the default will remain sandbox-only; this ticket does not itself authorize personal-Collection access.
- [ ] Define and verify the complete setup/update experience, including schema/Templates/shared styling, media responsibilities, new-Card Deck placement, tag semantics, repeat runs, source validation, stale approvals, and partial-failure recovery.
- [ ] Verify deletion persists in the Collection before YAML cleanup, with interruption/retry coverage that prevents recreation.
- [ ] Add automated integration coverage and an agreed step-by-step Anki Desktop acceptance walkthrough for the final interface and supported scope.
- [ ] Obtain explicit acceptance of the final integration before changing the default; sandbox evidence from tickets 07/08 alone does not trigger this transition again.
- [ ] At that point, update root and agent instructions, tool guides, all Note Type workflow documents, and relevant tests together. Decide whether CSV remains a supported fallback and document its different import semantics.
- [ ] Preserve existing YAML identities, generated CSV artifacts/import symlinks, media, and Collection data during the transition; do not silently migrate or delete them.

## Questions to resolve

- What constitutes finalized integration, and which of tickets 09–13 must land before the default changes?
- Which Collection targets must be supported, and what safety, recovery, and acceptance requirements apply to each?
- What exact invocation, subcommands, defaults, approvals, and output contracts should the final command expose?
- How should the CSV default coexist with the optional headless path until acceptance, and what fallback remains afterward?

## Scope

This is a follow-up integration/transition ticket, not an implementation-ready specification. Recording it does not implement tickets 09–13, lift sandbox guards, modify a Collection, or make headless import the default now.

## Comments

- 2026-11-17: User requested: “make the default workflow to use the csv conversion, and create a ticket to finalize the integration and make it the default workflow.” Restored the documented CSV/Desktop default now; deferred the future headless-default transition to this ticket.
