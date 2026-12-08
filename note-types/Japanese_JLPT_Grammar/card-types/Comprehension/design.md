# Card Type: Comprehension

**Parent Note Type:** `Japanese_JLPT_Grammar`

---

## Learning Intention

Test whether the learner can read a natural Japanese sentence without furigana, recognize the highlighted grammar chunk in context, and recall its meaning, nuance, and formation. Rotating across the Note's 4–5 example sentences daily prevents memorizing a single sentence cue; Front/Back synchronization depends on shared storage or the local date remaining unchanged.

---

## Front Template

**File:** `front.html`

| Element | Field | Notes |
|---|---|---|
| Grammar ID attribute | `{{GrammarID}}` | Stored on `.card-front[data-grammar-id]` for deterministic daily hashing and `sessionStorage` keying. |
| Active sentence | `{{kanji:Example1}}` … `{{kanji:Example5}}` | All filled example slots are rendered server-side by Anki with `{{kanji:...}}` (furigana stripped, `<b>` highlight preserved) inside `#jlpt-front-slots`. Inline JS selects the daily slot and writes it into `#jlpt-front-sentence`. Defaults to `Example1` if JS is disabled. |

---

## Back Template

**File:** `back.html`

| Element | Field | Notes |
|---|---|---|
| Active sentence (revealed) | `{{furigana:Example1}}` … `{{furigana:Example5}}` | Same daily-selected example as the Front, rendered with furigana (`{{furigana:...}}`) and highlighted `<b>` span. |
| Active translation | `{{Example1_Translation}}` … `{{Example5_Translation}}` | English translation of the daily-selected example, shown directly beneath the hero sentence. |
| Active sentence audio | `#jlpt-hero-tts` → active slot's `{{tts ja_JP voices=Apple_Otoya_(Enhanced),Apple_Otoya:kanji:ExampleN}}` | Tap-to-play `Listen` button (`tappable` for AnkiMobile). Hidden by default and revealed by JS to click the active example row's native Anki TTS replay button without duplicating `TTSTag`s. |
| Grammar point & Level | `{{GrammarPoint}}`, `{{Level}}` | Canonical label paired with an `N4`/`N3` level pill badge. |
| Meaning | `{{Meaning}}` | Concise English gloss. |
| Formation | `{{Formation}}` | Mechanical connection rule. |
| Explanation | `{{Explanation}}` | Nuance, register, and usage restrictions. |
| All Examples | `{{furigana:Example1}}` … `{{furigana:Example5}}`, `{{tts ja_JP voices=Apple_Otoya_(Enhanced),Apple_Otoya:kanji:Example1}}` … `Example5`, `{{Example1_Translation}}` … `{{Example5_Translation}}` | All filled examples with furigana, per-example OS TTS play button (`kanji:` strips `[reading]`, furigana spacing, and `<b>` tags), and translations. The active front example receives the `.is-active` accent class. |
| Similar Grammar | `{{Related_Similar}}` | Conditional (`{{#Related_Similar}}`). Collapsible `<details open>` block. |
| Opposite / Contrast | `{{Related_Opposite}}` | Conditional (`{{#Related_Opposite}}`). Collapsible `<details open>` block. |
| Look-Alike Grammar | `{{Related_LookAlike}}` | Conditional (`{{#Related_LookAlike}}`). Collapsible `<details open>` block. |
| Notes | `{{Notes}}` | Conditional (`{{#Notes}}`). User-owned collapsible `<details>` block (collapsed by default). |

---

## Conditional Logic & Daily Rotation

- `{{#Example1}}` … `{{#Example5}}` emit only non-empty example slots in identical order on Front and Back.
- Inline JS hashes `GrammarID` (FNV-1a 32-bit) and combines it with the local calendar day number: `idx = ((localDay + hash) >>> 0) % slots.length`.
- The Front saves `idx` in `sessionStorage` (`jlpt_grammar_slot::comp::<GrammarID>`), and the Back reads it first. If that value is unavailable, the Back recalculates from the current local date; crossing midnight can therefore select a different example. Shared storage behavior must be checked on each intended client.
- `{{#Related_Similar}}`, `{{#Related_Opposite}}`, `{{#Related_LookAlike}}`, and `{{#Notes}}` hide empty optional sections completely.
- OS TTS (`{{tts ja_JP voices=Apple_Otoya_(Enhanced),Apple_Otoya:kanji:ExampleN}}`) is placed only on the Back Template for tap-to-play review. Enable **"Don't play audio automatically"** in Deck Options so Anki does not auto-read all filled examples on flip.

---

## Styling Notes (`../../style.css`)

- Shared by both Card Types of `Japanese_JLPT_Grammar`; Production-specific rules are scoped to `.production`.
- Highlighted `<b>` spans use `#1a6ebd` in light mode and `#6ab0ff` under `.nightMode`.
- Ruby readings (`rt`) are subdued (`0.56em`) so furigana stays readable without crowding line height (`1.9`–`1.95`).
