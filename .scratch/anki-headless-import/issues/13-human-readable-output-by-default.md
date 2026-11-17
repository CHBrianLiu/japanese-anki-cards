# 13: Default to human-readable reports with opt-in JSON

**Status:** needs-triage

**What to build:** Make command output readable for humans by default, using a table or structured text report. Emit JSON only when explicitly requested. Coordinate output options with the final unified command interface discussion in ticket 11; exact flags and report layout are not decided.

**Current gap:** The guided walkthrough requires authors to inspect long nested JSON reports to understand proposed changes, application results, and errors.

## Required outcomes

- [ ] Default output presents a scannable human-readable table or report for preview and application.
- [ ] Clearly distinguish proposed/rehearsed changes from persisted application results, including no-op outcomes.
- [ ] Summarize Note additions, updates, unchanged Notes, newly generated Cards and requested Deck placement, and shared Note Type/Template/styling effects. Show relevant Field and tag differences for review.
- [ ] Keep the approval token and next required action easy to find and copy; do not hide shared-change impact or destructive-operation scope in summaries.
- [ ] Render failures and partial completion clearly, distinguishing verified committed progress from unapplied changes and stating recovery steps.
- [ ] Provide an explicit JSON output option for automation, with machine-readable results and errors uncontaminated by human-only output.
- [ ] Preserve exit-code semantics and approval/safety behavior regardless of output format.
- [ ] Update documentation and command-level tests for default human output and requested JSON output.

## Questions to resolve

- Choose table versus sectioned report layouts, detail levels, and handling of long, multiline, HTML, and Japanese Field values without concealing material changes.
- Choose the explicit JSON option and stdout/stderr contract, including failures and partial progress.
- Define consistent output across the eventual subcommands, including Deck creation and tagged Note deletion once implemented.

## Scope

Record as a follow-up improvement; no output formatting or CLI implementation is changed by this ticket.

## Comments

- 2026-11-17: After the walkthrough, the user requested: “the output is hard read for human. we use default to a table or report, and json when requested.”
