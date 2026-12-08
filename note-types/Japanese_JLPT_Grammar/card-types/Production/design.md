# Card Type: Production

**Parent Note Type:** `Japanese_JLPT_Grammar`

---

## Learning Intention

Test whether the learner can actively produce the full tested grammar chunk (both grammar selection and morphological attachment) given a gapped Japanese sentence without furigana and its English translation as the meaning hint. Rotating daily across the Note's 4–5 examples forces productive transfer across varied contexts and inflections.

---

## Front Template

**File:** `front.html`

| Element | Field | Notes |
|---|---|---|
| Grammar ID attribute | `{{GrammarID}}` | Stored on `.card-front.production[data-grammar-id]` for daily slot hashing and `sessionStorage` keying. |
| Gapped sentence | `{{kanji:Example1}}` … `{{kanji:Example5}}` | Selected daily from `#jlpt-front-slots` (rendered server-side by Anki with `{{kanji:...}}`), then inline JS replaces every `<b>` element inside `#jlpt-prod-sentence` with `＿＿＿`. |
| Translation hint | `{{Example1_Translation}}` … `{{Example5_Translation}}` | Matching English translation for the daily-selected example, displayed below the gapped sentence under the `Translation Hint` label. |

---

## Back Template

**File:** `back.html`

| Element | Field | Notes |
|---|---|---|
| Revealed sentence | `{{furigana:Example1}}` … `{{furigana:Example5}}` | Same daily-selected example rendered with furigana (`{{furigana:...}}`) and the full `<b>` answer span visible in accent blue. |
| Translation | `{{Example1_Translation}}` … `{{Example5_Translation}}` | Matching English translation repeated for continuity. |
| Active sentence audio | `#jlpt-hero-tts` → active slot's `{{tts ja_JP voices=Apple_Otoya_(Enhanced),Apple_Otoya:kanji:ExampleN}}` | Tap-to-play `Listen` button (`tappable` for AnkiMobile). Hidden by default and revealed by JS to click the active example row's native Anki TTS replay button without duplicating `TTSTag`s. |
| Full reference panel | `{{GrammarPoint}}`, `{{Level}}`, `{{Meaning}}`, `{{Formation}}`, `{{Explanation}}`, all filled examples (each with `{{tts ja_JP voices=Apple_Otoya_(Enhanced),Apple_Otoya:kanji:ExampleN}}`), `{{Related_Similar}}`, `{{Related_Opposite}}`, `{{Related_LookAlike}}`, `{{Notes}}` | Matches the Comprehension Back Template layout, highlighting the tested example in `.examples-list` with `.is-active`. |

---

## Conditional Logic & Daily Rotation

- `{{#Example1}}` … `{{#Example5}}` emit only non-empty example slots in identical order on Front and Back.
- Without JavaScript, the Front shows `Example1` and its translation; `<noscript>` styling hides each bold answer and displays a gap in its place.
- Inline JS selects slot `idx = ((localDay + hash) >>> 0) % slots.length`, stores it in `sessionStorage` (`jlpt_grammar_slot::prod::<GrammarID>`), populates `#jlpt-prod-sentence` and `#jlpt-prod-hint`, and blanks every `<b>` element in `#jlpt-prod-sentence` to `＿＿＿` (supporting discontinuous patterns with multiple `<b>` spans).
- The Back reads `sessionStorage` first and recalculates from the current local date if the saved value is unavailable. If the local date changes between sides and storage is not shared, the examples can differ; verify storage behavior on each intended client.
- `{{#Related_Similar}}`, `{{#Related_Opposite}}`, `{{#Related_LookAlike}}`, and `{{#Notes}}` hide empty optional sections.
- OS TTS (`{{tts ja_JP voices=Apple_Otoya_(Enhanced),Apple_Otoya:kanji:ExampleN}}`) is omitted from the Front Template (where speaking the sentence would spoil the blanked grammar span) and included only on the Back Template. Enable **"Don't play audio automatically"** in Deck Options so Anki does not auto-read all filled examples on flip.

---

## Styling Notes (`../../style.css`)

- Production-specific spacing and hint styles are scoped to `.production` so they never leak into `Comprehension` regardless of Card Type order.
- The blanked `＿＿＿` remains inside the `<b>` element, keeping the accent color (`#1a6ebd` / `#6ab0ff`) to visually anchor the target gap.
