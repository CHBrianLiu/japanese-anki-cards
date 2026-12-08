# 07: Import into Anki Decks and Update Repository Docs

**What to build:** Import all generated N4 and N3 CSVs into `Japanese::JLPT::N4::Grammar` and `Japanese::JLPT::N3::Grammar`, verify idempotent re-import on `GrammarID`, and document the new Note Type and linter in repository READMEs.

**Blocked by:** 05, 06

**Status:** needs-info

## Acceptance Criteria

- [ ] `Japanese_JLPT_Grammar` Note Type (21 Fields, 2 Card Types, shared `style.css`) installed and verified in Anki Desktop.
- [ ] All 45 chapter CSVs imported cleanly (314 Notes, 628 Cards).
- [ ] Idempotent re-import verified: re-importing an unchanged or updated CSV updates existing Notes by `GrammarID` without creating duplicates or overwriting user-edited `Notes`.
- [x] `tools/README.md` (and `README.md` if appropriate) updated to reference `tools/jlpt_grammar_lint/`.

## Comments

- 2026-12-07: Added the grammar linter to `tools/README.md`. Desktop installation, Card review, import, and idempotent re-import remain unverified. Confirm how to preserve the user-owned `Notes` Field before importing updates; the authored CSV contains empty values for it.
- 2026-12-07: An independent audit verified all 45 generated CSVs byte-for-byte against current converter output and confirmed the 314 IDs and 45 root symlinks. Added a Note Type-specific Desktop checklist for collision, Field, Deck, `Notes`, tag, and re-import checks. These checks remain unperformed in Desktop; the guarded workflow replaces managed Fields and tags and is not a preservation workaround. The audit also identified a Production no-JavaScript fallback issue and a midnight synchronization limitation for follow-up.
- 2026-12-07: A deterministic Template-script reproduction confirmed that Front and Back can select different examples across midnight when `sessionStorage` is unavailable or not shared. Maintaining both daily rotation and guaranteed synchronization requires a reliable cross-side state mechanism; a fixed example would sacrifice rotation. Check intended Anki clients and choose a design before claiming this behavior is resolved.
- 2026-12-07: Fixed the Production Front's disabled-JavaScript fallback to visually blank bold answer spans, with an automated native-render/Chrome regression test. This has not been verified in Desktop or mobile clients. Updated both Card Type design documents to describe the unresolved midnight limitation accurately.
- 2026-12-07: User prefers keeping daily rotation rather than switching to a fixed example. The potential midnight mismatch without shared `sessionStorage` remains a documented limitation; verify behavior on intended clients.
