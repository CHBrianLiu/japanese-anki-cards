# Specification: `Japanese_JLPT_Grammar` (JLPT N4 + N3)

**Feature slug:** `jlpt-grammar`  
**Status:** Approved plan, implementation in progress  
**Date:** 2026-12-07

---

## 1. Goal & Scope

Build a clean, original, repository-managed Anki grammar deck covering the **JLPT N4** and **JLPT N3** syllabi under a new Note Type **`Japanese_JLPT_Grammar`**:

- **Granularity:** 1 Note per syllabus grammar point → **314 Notes** (146 N4 across chapters 1–20 + 168 N3 across chapters 1–25) → **628 Cards** (Comprehension + Production).
- **Combined syllabus entries** (e.g., `～うちに・～ないうちに`, `～ように・～ないように`) remain a single Note whose examples cover both forms.
- **Originality rule (D1):** `japanesejlpt.com` is used **strictly as a syllabus** (grammar point label, JLPT level, chapter, order, page slug extracted from `sitemap.xml` / chapter index). All example sentences, English translations, explanations, formation summaries, and related-point comparisons are **100% original**. Authoring and reviewing workflows never read or quote the site's page bodies.
- **Language (Q4):** English translations, meanings, and explanations.
- **Media (D5):** No audio and no images.

---

## 2. Target Decks & File Layout

```text
note-types/Japanese_JLPT_Grammar/
  note-type.md
  style.css
  card-types/
    Comprehension/
      front.html
      back.html
      design.md
    Production/
      front.html
      back.html
      design.md
  entries/
    entries-config.yaml
    001_n4_ch01.yaml … 020_n4_ch20.yaml   # deck: Japanese::JLPT::N4::Grammar
    101_n3_ch01.yaml … 125_n3_ch25.yaml   # deck: Japanese::JLPT::N3::Grammar
```

- **Target Decks:**
  - N4 files (`001_n4_ch01.yaml` … `020_n4_ch20.yaml`): `Japanese::JLPT::N4::Grammar`
  - N3 files (`101_n3_ch01.yaml` … `125_n3_ch25.yaml`): `Japanese::JLPT::N3::Grammar`
- **ID Strategy:** User-defined stable identifier in the first Field (`GrammarID`) using `{FileIndex}_{Sequence}`:
  - N4 chapter `CC` (`01`–`20`), item `NNNN` (`0001`+): `"0CC_NNNN"` (e.g., N4 ch. 1 item 1 → `"001_0001"`, N4 ch. 20 item 1 → `"020_0001"`).
  - N3 chapter `CC` (`01`–`25`), item `NNNN` (`0001`+): `"1CC_NNNN"` (e.g., N3 ch. 1 item 1 → `"101_0001"`, N3 ch. 25 item 1 → `"125_0001"`).
  - `GrammarID` is assigned once in `.scratch/jlpt-grammar/syllabus.yaml` and never reassigned or reused.
  - Always double-quoted in YAML (e.g. `GrammarID: "001_0001"`) to prevent octal/numeric parsing.

---

## 3. Note Type Schema (`Japanese_JLPT_Grammar`)

21 ordinary Fields plus native `Tags` metadata (CSV column 22, `#tags column:22`):

| # | Field Name | Req. | Purpose & Format |
|---|---|---|---|
| 1 | `GrammarID` | Yes | Quoted stable ID (`"001_0001"`). Never empty; never reassigned. |
| 2 | `GrammarPoint` | Yes | Canonical grammar label (e.g., `～たびに`). |
| 3 | `Level` | Yes | `N4` or `N3`. |
| 4 | `Meaning` | Yes | Concise English gloss (e.g., `every time; whenever`). |
| 5 | `Formation` | Yes | Mechanical connection rule (e.g., `V-dict / N + の + たびに`). |
| 6 | `Explanation` | Yes | 2–4 concise English sentences covering nuance, register, and key restrictions. |
| 7 | `Example1` | Yes | Japanese example #1 with Anki furigana (`漢字[よみ]`) and `<b>...</b>` full tested span. |
| 8 | `Example1_Translation` | Yes | Natural English translation of `Example1`. |
| 9 | `Example2` | Yes | Japanese example #2 (same rules). |
| 10 | `Example2_Translation` | Yes | Natural English translation of `Example2`. |
| 11 | `Example3` | Yes | Japanese example #3 (same rules). |
| 12 | `Example3_Translation` | Yes | Natural English translation of `Example3`. |
| 13 | `Example4` | Yes | Japanese example #4 (same rules). |
| 14 | `Example4_Translation` | Yes | Natural English translation of `Example4`. |
| 15 | `Example5` | No | Optional 5th Japanese example (if filled, `Example5_Translation` must also be filled). |
| 16 | `Example5_Translation` | No | Optional English translation of `Example5` (paired with `Example5`). |
| 17 | `Related_Similar` | No | YAML array (`format: html_list`) of `{grammar, level, note}` near-synonyms; rendered to `<ul><li>...</li></ul>` on CSV conversion. |
| 18 | `Related_Opposite` | No | YAML array (`format: html_list`) of `{grammar, level, note}` opposites/contrasts; rendered to `<ul><li>...</li></ul>` on CSV conversion. |
| 19 | `Related_LookAlike` | No | YAML array (`format: html_list`) of `{grammar, level, note, contrast}` look-alikes; rendered to `<ul><li>...</li></ul>` on CSV conversion. |
| 20 | `Notes` | No | **User-owned Field.** Authoring leaves it empty (`Notes:`), so generated CSVs contain an empty value. Preservation of existing Collection content on Desktop re-import must be tested; the guarded importer replaces managed Fields. |
| 21 | `SyllabusRef` | Yes | Traceability slug from syllabus (e.g., `n3/tabi-ni`). |
| — | `Tags` | No | Native Note metadata (CSV column 22): e.g., `JLPT::N4 JLPT::N4::ch01 needs_review`. Remove `needs_review` after user acceptance. |

### CSV Newline Preservation Note

`tools/yaml_to_csv/yaml_to_csv.py` replaces internal `\n` with `<br>`. Therefore:
- HTML list fields (`Related_Similar`, `Related_Opposite`, `Related_LookAlike`) **must not** contain literal newlines; write them as single-line strings or folded scalars (`>-`) with no blank lines.
- Single-paragraph fields (`Explanation`, `Example*`, `Example*_Translation`, `Formation`, `Meaning`) should likewise avoid literal newlines unless `<br>` is intentionally desired (e.g., a deliberate line break in `Formation`).

---

## 4. Card Types & Daily Rotation Mechanics

### Card Type 1: `Comprehension`

- **Front:** One daily-selected example rendered via `{{kanji:ExampleN}}` (furigana hidden, `<b>` highlight visible).
- **Back:**
  - The same selected example rendered via `{{furigana:ExampleN}}` + its English translation.
  - Answer panel: `GrammarPoint` + `Level` badge, `Meaning`, `Formation`, `Explanation`.
  - All filled examples (`Example1`…`Example5` when non-empty) with `{{furigana:ExampleN}}` and translations (highlighting which one was shown on the front, or showing all cleanly in a list).
  - Conditional sections for non-empty `Related_Similar`, `Related_Opposite`, `Related_LookAlike`.
  - Conditional collapsible `Notes` section (`{{#Notes}}...{{/Notes}}`).

### Card Type 2: `Production`

- **Front:** One daily-selected example rendered via `{{kanji:ExampleN}}` with every `<b>` element blanked to `＿＿＿`, plus that example's English translation as the meaning hint.
- **Back:** The same selected example revealed via `{{furigana:ExampleN}}` (with `<b>` visible) + its English translation, followed by the same full reference reveal as Comprehension.

### Daily Rotation & Front/Back Sync

1. Templates emit all filled example slots inside a hidden DOM data container (`hidden`), rendering both `{{kanji:ExampleN}}` and `{{furigana:ExampleN}}` server-side via Anki's built-in filters.
2. On the **Front**, inline JS computes:
   - `localDayNumber = Math.floor(new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() / 86400000)` (pure local calendar date, DST-safe using `Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / 86400000`).
   - Deterministic 32-bit hash of `GrammarID` (FNV-1a).
   - `index = (localDayNumber + hash(GrammarID)) % filledSlots.length`.
   - Stores `String(index)` in `sessionStorage` under key `jlpt_grammar_slot::<GrammarID>` (wrapped in `try/catch` for restricted WebViews).
3. On the **Back**, inline JS reads `sessionStorage` first (falling back to the exact same `(localDayNumber + hash(GrammarID)) % filledSlots.length` formula if `sessionStorage` is unavailable or empty). If storage is not shared and the local date changes mid-Card, Front and Back can mismatch; guaranteed synchronization requires a separate design decision.
4. **No-JS fallback:** `Example1` is rendered directly in the visible container by default. On Production, `<noscript>` styling visually replaces each bold answer with a gap; verify this presentation on each intended client.

The user prefers retaining daily rotation over switching to a fixed example. The
midnight limitation remains open for any future solution that preserves rotation.

---

## 5. Verified Anki Furigana + `<b>` Rules

Verified against Anki's native `{{kanji:...}}` and `{{furigana:...}}` renderer:

1. **Space before kanji token after kana/punctuation:** Place a single ASCII space immediately before `漢字[よみ]` when preceded by kana, punctuation, or `」`/`「`/`（`/`、`:
   - Correct: `この 写真[しゃしん]を 見[み]て`, `<b>お 菓子[かし]</b>`, `「<b>本当[ほんとう]に</b>」と 言[い]った。`
   - Anki consumes that space and attaches `<ruby>` only to the kanji run.
2. **Never place a space immediately before `<b>`:**
   - Correct: `行[い]く<b>前[まえ]に</b>`
   - Wrong: `行[い]く <b>前[まえ]に</b>` (Anki leaves a visible gap before `<b>`).
3. **Never place a space immediately before plain kana (no `[reading]`):**
   - Correct: `<b>冷[さ]めないうちに</b>`
   - Wrong: `<b>冷[さ]めない うちに</b>` (visible gap).
4. **No space needed right after `<b>` before a kanji token:**
   - Correct: `教室[きょうしつ]に<b>入[はい]ると</b>`
   - Exception: if kana precedes a kanji token *inside* `<b>`, do add a space before that inner kanji token: `<b>お 菓子[かし]</b>`, `<b>食[た]べる 前[まえ]に</b>`.
5. **No space at the very start of a sentence** before a kanji token:
   - Correct: `明日[あした]は 雨[あめ]だ。`
6. **Full tested span inside `<b>...</b>` (D6):**
   - Wrap the full conjugated/connected target chunk being tested (e.g., `<b>入[はい]ると</b>`, `<b>食[た]べたばかり</b>`, `<b>読[よ]むたびに</b>`), not only the abstract particle.
   - Discontinuous patterns wrap each required part in its own `<b>...</b>` (e.g., `使[つか]え<b>ば</b>使[つか]う<b>ほど</b>` or `<b>いくら</b>高[たか]く<b>ても</b>`).
   - Production Cards blank every `<b>` element to `＿＿＿`, so every `<b>` span must make sense as a recall blank.

---

## 6. Authoring Style Guide

### Examples (`Example1`–`Example4`, optional `Example5`)
- **Level fit:**
  - N4 Notes: vocabulary and surrounding grammar stay within N5–N4.
  - N3 Notes: vocabulary and surrounding grammar stay within N5–N3 (never introduce obscure N2/N1 grammar in the carrier sentence unless unavoidable).
- **Length & naturalness:** Natural, everyday conversational or written Japanese, roughly **12–40 Japanese characters** (excluding furigana brackets and HTML tags).
- **Variety across the 4 examples:**
  - Mix polite (`です/ます`) and plain (`だ/る`) registers where natural for the grammar point.
  - Cover different attachment types declared in `Formation` (e.g., Verb, い-adj, な-adj, Noun) and both forms of combined syllabus entries (e.g., affirmative & negative in `～うちに・～ないうちに`).
  - Include varied real-life contexts (daily routine, work/school, travel, friends/family, short dialogue line where natural).
- **Furigana coverage:** Add `[reading]` to every kanji word/stem in Japanese examples so learners can verify readings on the back while reading clean kanji on the front. Use standard hiragana readings (no katakana readings unless stylistically standard, no okurigana inside brackets: `食[た]べる`, not `食べる[たべる]`).
- **Translations:** Idiomatic, accurate English that preserves the target grammar's nuance so the Production Card hint uniquely cues the target structure without giving away awkward literal glosses.

### `Meaning`, `Formation`, `Explanation`
- **`Meaning`:** Short gloss (3–12 words), semicolon-separated if multiple senses.
- **`Formation`:** Compact, consistent notation:
  - `V-dict`, `V-ない`, `V-た`, `V-て`, `V-ます-stem`, `V-volitional`, `V-potential`, `V-ば`, `V-plain`
  - `い-adj`, `い-adj (～く)`, `な-adj + な`, `な-adj (stem)`
  - `N`, `N + の`, `N + だ / な`
  - Use `/` to separate alternatives and `+` for attachment.
- **`Explanation`:** 2–4 sentences explaining core nuance, register (spoken/written/formal/casual), key constraints (e.g., subject restrictions, tense limits, volitionality), and common learner pitfalls.

### Related Grammar (`Related_Similar`, `Related_Opposite`, `Related_LookAlike`)
- Sourced from the user-approved `.scratch/jlpt-grammar/related-map.yaml` (once built; P2 currently postponed).
- May reference **any JLPT level** (N5, N4, N3, N2, N1); always specify `level` explicitly.
- Authored as clean YAML arrays (`format: html_list` in `entries-config.yaml`) and automatically rendered into single-line `<ul><li>...</li></ul>` HTML by `yaml_to_csv.py`:
  ```yaml
  Related_Similar:
    - grammar: ～[target]
      level: N3
      note: One-line nuance/register distinction.
  Related_LookAlike:
    - grammar: ～[target]
      level: N3
      note: One-line form/meaning distinction.
      contrast: Short contrast pair A vs. B
  ```
- Leave any unused Related Field empty (`Related_Opposite:`). Never fabricate forced entries just to fill a slot.

---

## 7. Automated Linter (`tools/jlpt_grammar_lint/`)

Checks both `.scratch/jlpt-grammar/related-map.yaml` and `note-types/Japanese_JLPT_Grammar/entries/*.yaml`:

1. **Schema & IDs:** Valid `notetype`, `deck`, quoted string `GrammarID` matching filename index and syllabus, unique IDs, valid `Level` (`N4`/`N3`), valid `SyllabusRef` matching `syllabus.yaml`, `Notes` Field empty during authoring.
2. **Examples:** `Example1`–`Example4` and translations present; if `Example5` or `Example5_Translation` is set, both must be set; every filled `ExampleN` contains at least one non-empty `<b>...</b>` span; clean length check (warn if outside 10–55 visible Japanese chars).
3. **Furigana & spacing lint:**
   - Balanced `[` `]` and `<b>` `</b>` tags; no nested `<b>`.
   - No space immediately before `<b>` (` <b>`).
   - No space immediately before plain kana without `[reading]`.
   - No leading space in an example.
   - Space required before `漢字[よみ]` when preceded immediately by kana or Japanese punctuation (not start-of-string, not `<b>`, not another `]` or space).
   - Bracket readings contain only hiragana/katakana/ー (no kanji, no Latin, no spaces).
   - No unannotated kanji characters in `ExampleN`.
4. **HTML safety:** No literal newlines in `Related_*` fields; valid `<ul><li>...</li></ul>` structure when non-empty.
5. **Anki native render smoke check:** Using `tools/headless_import/.venv/bin/python` (`anki.collection.Collection` in a temporary directory), render `{{kanji:ExampleN}}` and `{{furigana:ExampleN}}` and verify:
   - `{{kanji:...}}` strips all `[reading]` brackets cleanly (no leftover `[` or `]`).
   - `{{furigana:...}}` produces valid `<ruby>...</ruby>` with no stray spaces right before `<b>` or broken bracket remnants.
6. **Relationship map validation (`--check-related-map`):**
   - Every source ID exists in `syllabus.yaml`.
   - Every N4/N3 internal target references a valid `grammar_id` in `syllabus.yaml`; external targets explicitly specify `level` (`N5`, `N2`, `N1`) and `label`.
   - Reciprocity check: for every internal N4/N3 link `A -> B` in `similar`, `opposite`, or `look_alike`, verify `B -> A` exists in the matching category (no self-links, no duplicates).

---

## 8. Phased Execution & Exit Gates

| Phase | Ticket | Deliverable | Exit Gate |
|---|---|---|---|
| **P0** | — | `.scratch/jlpt-grammar/spec.md` + `issues/01–07` | Spec & tickets written |
| **P1** | `01` | `.scratch/jlpt-grammar/syllabus.yaml` + extractor script | 146 N4 + 168 N3; unique stable IDs; no page bodies |
| **P2** | `02` | `.scratch/jlpt-grammar/related-map.yaml` | Reciprocity + validity checks pass; **user review before writing examples** |
| **P3** | `03` | `note-types/Japanese_JLPT_Grammar/` + `tools/jlpt_grammar_lint/` | AGENTS.md §6, `test_shared_styling.py`, and Anki render smoke tests pass |
| **P4** | `04` | Pilot `001_n4_ch01.yaml` + CSV | Independent review + lint + CSV + **user review of actual Cards** |
| **P5a** | `05` | N4 chapters 2–20 YAML + CSVs | Per-chapter review + lint + CSV |
| **P5b** | `06` | N3 chapters 1–25 YAML + CSVs | Per-chapter review + lint + CSV |
| **P6** | `07` | Desktop import + docs update | Idempotent re-import on `GrammarID` verified |
