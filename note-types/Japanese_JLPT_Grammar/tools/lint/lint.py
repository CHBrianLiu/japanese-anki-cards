#!/usr/bin/env python3
"""
Linter for Japanese_JLPT_Grammar entries and .scratch/jlpt-grammar/related-map.yaml.

Usage:
    # Check relationship map (reciprocity + target validity)
    tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/lint.py --check-related-map

    # Lint one chapter YAML file (static + Anki native render smoke check)
    tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/lint.py --file note-types/Japanese_JLPT_Grammar/entries/001_n4_ch01.yaml

    # Lint all chapter YAML files under note-types/Japanese_JLPT_Grammar/entries/
    tools/headless_import/.venv/bin/python note-types/Japanese_JLPT_Grammar/tools/lint/lint.py
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Error: PyYAML is required. Run using tools/headless_import/.venv/bin/python or tools/yaml_to_csv/.venv/bin/python.")

try:
    from anki.collection import Collection as AnkiCollection
except ImportError:
    AnkiCollection = None


NOTE_TYPE_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = NOTE_TYPE_DIR.parents[1]
DEFAULT_SYLLABUS = REPO_ROOT / ".scratch/jlpt-grammar/syllabus.yaml"
DEFAULT_RELATED_MAP = REPO_ROOT / ".scratch/jlpt-grammar/related-map.yaml"
DEFAULT_ENTRIES_DIR = NOTE_TYPE_DIR / "entries"
NOTETYPE_NAME = "Japanese_JLPT_Grammar"

KANJI_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf々]")
KANA_READING_RE = re.compile(r"^[\u3041-\u3096\u30a1-\u30fa\u30fc・]+$")
# Characters that Anki will accidentally pull into <rb> if directly followed by Kanji[reading] without a space
NEEDS_SPACE_BEFORE_KANJI_RE = re.compile(
    r"([\u3041-\u3096\u30a1-\u30fa\u30fc、。！？「」『』（）・…〜～0-9０-９A-Za-z])([\u4e00-\u9fff\u3400-\u4dbf]+)\["
)
# Detect ASCII space NOT followed by a kanji/counter token with [reading] (and not between ASCII words)
# We handle this cleanly by scanning spaces in context.
VALID_LEVELS = {"N4", "N3"}
VALID_EXTERNAL_LEVELS = {"N5", "N2", "N1"}
ALL_JLPT_LEVELS = {"N5", "N4", "N3", "N2", "N1"}
RELATED_FIELDS = ("Related_Similar", "Related_Opposite", "Related_LookAlike")
NON_FURIGANA_FIELDS = (
    "GrammarPoint",
    "Meaning",
    "Formation",
    "Explanation",
    "Example1_Translation",
    "Example2_Translation",
    "Example3_Translation",
    "Example4_Translation",
    "Example5_Translation",
)
RAW_FURIGANA_BRACKET_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf々]\[[\u3041-\u3096\u30a1-\u30fa\u30fc・]+\]")
RELATED_MAP_CATS = ("similar", "opposite", "look_alike")


@dataclass
class LintResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


class SimpleHTMLTagValidator(HTMLParser):
    """Validate balanced allowed tags in an HTML snippet."""

    def __init__(self, allowed_tags: set[str]) -> None:
        super().__init__(convert_charrefs=False)
        self.allowed_tags = allowed_tags
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in self.allowed_tags:
            self.errors.append(f"disallowed HTML tag <{tag}>")
            return
        if attrs:
            self.errors.append(f"unexpected attributes on <{tag}>")
        if tag == "b" and "b" in self.stack:
            self.errors.append("nested <b> tag is not allowed")
        self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.allowed_tags:
            self.errors.append(f"disallowed closing tag </{tag}>")
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"mismatched closing tag </{tag}>")
            return
        self.stack.pop()

    def close(self) -> None:
        super().close()
        if self.stack:
            self.errors.append(f"unclosed tag(s): {', '.join(self.stack)}")


def load_syllabus(syllabus_path: Path) -> dict[str, dict]:
    if not syllabus_path.exists():
        raise FileNotFoundError(f"Syllabus file not found: {syllabus_path}")
    data = yaml.safe_load(syllabus_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ValueError(f"Invalid syllabus format: {syllabus_path}")
    by_id: dict[str, dict] = {}
    for row in data["entries"]:
        gid = row.get("grammar_id")
        if not isinstance(gid, str):
            raise ValueError(f"Non-string grammar_id in syllabus: {gid!r}")
        by_id[gid] = row
    return by_id


def lint_example_sentence(text: str, ctx: str, result: LintResult) -> None:
    """Validate Anki furigana + <b> rules on a single Japanese example sentence."""
    if not isinstance(text, str) or not text.strip():
        result.error(f"{ctx}: example is empty")
        return

    if text != text.strip():
        result.error(f"{ctx}: leading or trailing whitespace in example")

    if "\n" in text or "\r" in text:
        result.error(f"{ctx}: literal newline not allowed in example sentence")

    # 1. HTML tag balance (only <b> allowed)
    parser = SimpleHTMLTagValidator(allowed_tags={"b"})
    parser.feed(text)
    parser.close()
    for err in parser.errors:
        result.error(f"{ctx}: {err}")

    bold_spans = re.findall(r"<b>(.*?)</b>", text)
    if not bold_spans:
        result.error(f"{ctx}: must contain at least one <b>...</b> tested span")
    for span in bold_spans:
        if not span.strip():
            result.error(f"{ctx}: empty <b></b> span")

    # 2. Never place a space immediately before <b>
    if " <b>" in text or "\u3000<b>" in text:
        result.error(f"{ctx}: forbidden space immediately before <b> (leaves a visible gap in Anki)")

    if "\u3000" in text:
        result.error(f"{ctx}: full-width space (U+3000) found; use ASCII space only before Kanji[reading]")

    # 3. Balanced brackets and valid kana readings
    depth = 0
    for ch in text:
        if ch == "[":
            depth += 1
            if depth > 1:
                result.error(f"{ctx}: nested '[' in furigana")
                break
        elif ch == "]":
            depth -= 1
            if depth < 0:
                result.error(f"{ctx}: unmatched ']' in furigana")
                break
    if depth > 0:
        result.error(f"{ctx}: unclosed '[' in furigana")

    for m in re.finditer(r"\[([^\[\]]*)\]", text):
        reading = m.group(1)
        if not reading:
            result.error(f"{ctx}: empty furigana bracket '[]'")
        elif not KANA_READING_RE.fullmatch(reading):
            result.error(f"{ctx}: invalid furigana reading '[{reading}]' (must be hiragana/katakana)")

    # 4. Space required before Kanji[reading] after kana/punctuation
    for m in NEEDS_SPACE_BEFORE_KANJI_RE.finditer(text):
        # Allow compounds like 一ヶ[いっか] or 締め切[しめき] where the preceding char is inside a kanji+kana compound?
        # No: standard style splits kanji tokens cleanly so <rb> never swallows kana/punctuation.
        result.error(
            f"{ctx}: missing space before '{m.group(2)}[' after '{m.group(1)}' "
            f"(Anki would attach <rb> to '{m.group(1)}{m.group(2)}')"
        )

    # 5. Every ASCII space must be immediately followed by a token that ends in [reading]
    #    (except spaces between ASCII/Latin words if an English term appears).
    for m in re.finditer(r" ", text):
        pos = m.start()
        after = text[pos + 1 :]
        before = text[:pos]
        # Allow space between two ASCII word characters (e.g. "New York")
        if before and after and before[-1].isascii() and before[-1].isalnum() and after[0].isascii() and after[0].isalnum():
            continue
        # Otherwise, the token starting right after the space must contain kanji/counter and '[' before any space/tag/kana-only stop
        if not re.match(r"[\u4e00-\u9fff\u3400-\u4dbf々0-9０-９ヶヵ]+\[", after):
            snippet = text[max(0, pos - 6) : min(len(text), pos + 12)]
            result.error(
                f"{ctx}: stray space before non-furigana token near '{snippet}' "
                f"(Anki will render a visible gap)"
            )

    # 6. Check for unannotated kanji (kanji not followed by a kanji run + [reading])
    no_tags = re.sub(r"</?b>", "", text)
    # Remove valid annotated runs: one or more kanji/々/digits/ヶ immediately followed by [...]
    stripped_annotated = re.sub(r"[\u4e00-\u9fff\u3400-\u4dbf々0-9０-９ヶヵ]+\[[^\[\]]+\]", "", no_tags)
    leftover_kanji = KANJI_RE.findall(stripped_annotated)
    if leftover_kanji:
        result.error(f"{ctx}: unannotated kanji character(s) without [reading]: {''.join(leftover_kanji)}")

    # 7. Visible Japanese length check (warning only)
    visible = re.sub(r"\[[^\[\]]+\]", "", no_tags).replace(" ", "")
    if len(visible) < 8 or len(visible) > 60:
        result.warn(f"{ctx}: unusual sentence length ({len(visible)} visible chars; target ~12–40)")


def lint_related_list(value, field_name: str, ctx: str, result: LintResult) -> None:
    """Validate structured YAML array for Related_Similar / Related_Opposite / Related_LookAlike."""
    if value is None or value == []:
        return
    if not isinstance(value, list):
        result.error(f"{ctx}: must be a YAML list of {{grammar, level, note}} items (got {type(value).__name__})")
        return

    allowed_keys = {"grammar", "level", "note", "contrast"}
    for idx, item in enumerate(value, start=1):
        ictx = f"{ctx}[{idx}]"
        if not isinstance(item, dict):
            result.error(f"{ictx}: must be a YAML mapping with grammar, level, note")
            continue
        unknown = set(item.keys()) - allowed_keys
        if unknown:
            result.error(f"{ictx}: unknown key(s): {', '.join(sorted(unknown))}")
        grammar = item.get("grammar")
        level = item.get("level")
        note = item.get("note")
        contrast = item.get("contrast")

        if not isinstance(grammar, str) or not grammar.strip():
            result.error(f"{ictx}: missing non-empty 'grammar'")
        if level not in ALL_JLPT_LEVELS:
            result.error(f"{ictx}: 'level' must be one of {sorted(ALL_JLPT_LEVELS)}, got {level!r}")
        if not isinstance(note, str) or not note.strip():
            result.error(f"{ictx}: missing non-empty 'note'")
        if field_name == "Related_LookAlike":
            if not isinstance(contrast, str) or not contrast.strip():
                result.error(f"{ictx}: Related_LookAlike item must include a non-empty 'contrast' pair")

        for k in ("grammar", "note", "contrast"):
            v = item.get(k)
            if isinstance(v, str):
                if "\n" in v or "\r" in v:
                    result.error(f"{ictx}.{k}: literal newline not allowed")
                m = RAW_FURIGANA_BRACKET_RE.search(v)
                if m:
                    result.error(
                        f"{ictx}.{k}: raw furigana syntax '{m.group(0)}' in non-furigana field "
                        f"(use parentheses like 方（かた） instead)"
                    )


def check_anki_render(entries: list[dict], file_label: str, result: LintResult) -> None:
    """Dry-render every ExampleN with Anki's real Collection renderer."""
    if AnkiCollection is None:
        result.warn(f"{file_label}: skipped Anki native render check (anki package not installed in this Python)")
        return

    with tempfile.TemporaryDirectory() as tmp:
        col = AnkiCollection(str(Path(tmp) / "lint_check.anki2"))
        try:
            mm = col.models
            m = mm.new("LintFuriganaCheck")
            mm.add_field(m, mm.new_field("Ex"))
            t = mm.new_template("Check")
            t["qfmt"] = "{{kanji:Ex}}"
            t["afmt"] = "{{furigana:Ex}}"
            mm.add_template(m, t)
            mm.add(m)

            for entry in entries:
                gid = entry.get("GrammarID", "?")
                for n in range(1, 6):
                    fname = f"Example{n}"
                    val = entry.get(fname)
                    if not val or not isinstance(val, str):
                        continue
                    note = col.new_note(m)
                    note["Ex"] = val
                    col.add_note(note, 1)
                    card = note.cards()[0]
                    out = card.render_output()
                    q = out.question_text
                    a = out.answer_text
                    ctx = f"[{file_label}] {gid} {fname} (Anki render)"

                    if "[" in q or "]" in q:
                        result.error(f"{ctx}: leftover bracket in {{{{kanji:}}}} output: {q!r}")
                    if "[" in a or "]" in a:
                        result.error(f"{ctx}: leftover bracket in {{{{furigana:}}}} output: {a!r}")
                    if "<ruby>" in q:
                        result.error(f"{ctx}: unexpected <ruby> in {{{{kanji:}}}} output: {q!r}")
                    if KANJI_RE.search(val) and "<ruby>" not in a:
                        result.error(f"{ctx}: expected <ruby> in {{{{furigana:}}}} output: {a!r}")
                    if " <b>" in q or " <b>" in a:
                        result.error(f"{ctx}: stray space before <b> in rendered output")
                    # Verify no <rb> accidentally swallowed punctuation or leading hiragana
                    for rb in re.findall(r"<rb>(.*?)</rb>", a):
                        if not rb:
                            result.error(f"{ctx}: empty <rb> tag in rendered output")
                        elif re.match(r"^[、。！？「」『』（）・…\u3041-\u3096]", rb):
                            result.error(f"{ctx}: <rb> swallowed leading kana/punctuation: '<rb>{rb}</rb>'")
                    # Verify no stray spaces between Japanese characters in rendered kanji output
                    plain_q = re.sub(r"</?b>", "", q)
                    if re.search(r"[^\x00-\x7f] [^\x00-\x7f]", plain_q):
                        result.error(f"{ctx}: stray visible space in {{{{kanji:}}}} output: {plain_q!r}")
        finally:
            col.close()


def lint_entry_file(
    yaml_path: Path,
    syllabus_by_id: dict[str, dict],
    entries_config: dict,
    allow_notes: bool = False,
    run_anki_render: bool = True,
) -> LintResult:
    result = LintResult()
    file_label = yaml_path.name

    try:
        raw = yaml_path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
    except Exception as exc:
        result.error(f"[{file_label}] Failed to parse YAML: {exc}")
        return result

    if not isinstance(data, dict):
        result.error(f"[{file_label}] Root YAML document must be a mapping")
        return result

    if data.get("notetype") != NOTETYPE_NAME:
        result.error(f"[{file_label}] notetype must be '{NOTETYPE_NAME}', got {data.get('notetype')!r}")

    deck = data.get("deck")
    if not deck or not isinstance(deck, str):
        result.error(f"[{file_label}] Missing or invalid top-level 'deck'")

    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        result.error(f"[{file_label}] 'entries' must be a non-empty list")
        return result

    config_fields = {f["name"]: bool(f.get("required", False)) for f in entries_config["fields"]}
    seen_ids: set[str] = set()

    # Check expected syllabus entries for this file name if matched
    expected_for_file = {
        gid for gid, row in syllabus_by_id.items() if row.get("file") == yaml_path.name
    }

    for idx, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            result.error(f"[{file_label}] Entry #{idx} is not a YAML mapping")
            continue

        gid = entry.get("GrammarID")
        ctx_prefix = f"[{file_label}] {gid!r}" if gid else f"[{file_label}] entry #{idx}"

        if not isinstance(gid, str) or not gid.strip():
            result.error(f"{ctx_prefix}: GrammarID must be a non-empty quoted string")
            continue

        if gid in seen_ids:
            result.error(f"{ctx_prefix}: duplicate GrammarID in file")
        seen_ids.add(gid)

        # Unknown fields
        unknown = set(entry.keys()) - set(config_fields.keys())
        if unknown:
            result.error(f"{ctx_prefix}: unknown field(s): {', '.join(sorted(unknown))}")

        # Required fields
        for fname, is_req in config_fields.items():
            if is_req:
                val = entry.get(fname)
                if val is None or (isinstance(val, str) and not val.strip()):
                    result.error(f"{ctx_prefix}: required field '{fname}' is missing or empty")

        # Cross-check against syllabus
        syl = syllabus_by_id.get(gid)
        if syl is None:
            result.error(f"{ctx_prefix}: GrammarID not found in syllabus.yaml")
        else:
            if entry.get("Level") != syl["level"]:
                result.error(
                    f"{ctx_prefix}: Level {entry.get('Level')!r} != syllabus level {syl['level']!r}"
                )
            if entry.get("SyllabusRef") != syl["slug"]:
                result.error(
                    f"{ctx_prefix}: SyllabusRef {entry.get('SyllabusRef')!r} != syllabus slug {syl['slug']!r}"
                )
            if deck and deck != syl["deck"]:
                result.error(
                    f"{ctx_prefix}: file deck {deck!r} != syllabus deck {syl['deck']!r}"
                )
            if syl["file"] != yaml_path.name and expected_for_file:
                result.error(
                    f"{ctx_prefix}: belongs in {syl['file']}, not {yaml_path.name}"
                )

        if entry.get("Level") not in VALID_LEVELS:
            result.error(f"{ctx_prefix}: Level must be N4 or N3, got {entry.get('Level')!r}")

        # Notes field must remain empty (user-owned)
        notes_val = entry.get("Notes")
        if not allow_notes and notes_val is not None and str(notes_val).strip():
            result.error(f"{ctx_prefix}: user-owned 'Notes' field must be empty in authored entries")

        # Examples 1..4 required, Example5 paired with Example5_Translation
        for n in range(1, 5):
            ex_val = entry.get(f"Example{n}")
            if isinstance(ex_val, str) and ex_val.strip():
                lint_example_sentence(ex_val, f"{ctx_prefix} Example{n}", result)

        ex5 = entry.get("Example5")
        ex5_tr = entry.get("Example5_Translation")
        ex5_set = ex5 is not None and str(ex5).strip() != ""
        ex5_tr_set = ex5_tr is not None and str(ex5_tr).strip() != ""
        if ex5_set != ex5_tr_set:
            result.error(f"{ctx_prefix}: Example5 and Example5_Translation must either both be filled or both empty")
        elif ex5_set:
            lint_example_sentence(str(ex5), f"{ctx_prefix} Example5", result)

        # Related structured YAML list fields
        for rf in RELATED_FIELDS:
            val = entry.get(rf)
            if val is not None:
                lint_related_list(val, rf, f"{ctx_prefix} {rf}", result)

        # Non-furigana fields must not contain raw Anki Kanji[reading] syntax
        # because templates render them without {{furigana:...}}
        for nff in NON_FURIGANA_FIELDS:
            val = entry.get(nff)
            if isinstance(val, str) and RAW_FURIGANA_BRACKET_RE.search(val):
                m = RAW_FURIGANA_BRACKET_RE.search(val)
                assert m is not None
                result.error(
                    f"{ctx_prefix} {nff}: raw furigana syntax '{m.group(0)}' in non-furigana field "
                    f"(use parentheses like 方（かた） instead)"
                )

    if expected_for_file:
        missing_from_file = sorted(expected_for_file - seen_ids)
        if missing_from_file:
            result.error(
                f"[{file_label}] Missing syllabus GrammarID(s) for this chapter: {', '.join(missing_from_file)}"
            )

    if run_anki_render:
        check_anki_render(entries, file_label, result)

    return result


def lint_related_map(related_map_path: Path, syllabus_by_id: dict[str, dict]) -> LintResult:
    result = LintResult()
    if not related_map_path.exists():
        result.error(f"Related map file not found: {related_map_path}")
        return result

    data = yaml.safe_load(related_map_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("entries"), dict):
        result.error(f"{related_map_path}: root must be a mapping with an 'entries' dict keyed by GrammarID")
        return result

    entries = data["entries"]
    syllabus_ids = set(syllabus_by_id.keys())
    map_ids = set(entries.keys())

    missing_ids = sorted(syllabus_ids - map_ids)
    extra_ids = sorted(map_ids - syllabus_ids)
    if missing_ids:
        result.error(f"related-map.yaml is missing {len(missing_ids)} syllabus ID(s), e.g.: {', '.join(missing_ids[:10])}")
    if extra_ids:
        result.error(f"related-map.yaml has {len(extra_ids)} unknown ID(s), e.g.: {', '.join(extra_ids[:10])}")

    # Collect internal links for reciprocity verification: (cat, src_id, dst_id)
    internal_links: dict[tuple[str, str], set[str]] = {}

    for gid, item in entries.items():
        if not isinstance(gid, str):
            result.error(f"Non-string GrammarID key in related-map.yaml: {gid!r}")
            continue
        if not isinstance(item, dict):
            result.error(f"[{gid}] entry must be a mapping")
            continue

        unknown_keys = set(item.keys()) - {"label", "level", "similar", "opposite", "look_alike"}
        if unknown_keys:
            result.error(f"[{gid}] unknown keys in related-map entry: {', '.join(sorted(unknown_keys))}")

        for cat in RELATED_MAP_CATS:
            raw_list = item.get(cat, [])
            if raw_list is None:
                raw_list = []
            if not isinstance(raw_list, list):
                result.error(f"[{gid}] '{cat}' must be a list")
                continue

            seen_targets: set[str] = set()
            internal_links[(cat, gid)] = set()

            for idx, rel in enumerate(raw_list, start=1):
                rctx = f"[{gid}] {cat}[{idx}]"
                if not isinstance(rel, dict):
                    result.error(f"{rctx}: must be a mapping")
                    continue

                target_id = rel.get("target_id")
                ext_level = rel.get("level")
                ext_label = rel.get("label")
                distinction = rel.get("distinction")
                contrast = rel.get("contrast")

                if target_id is not None:
                    if not isinstance(target_id, str):
                        result.error(f"{rctx}: target_id must be a quoted string, got {target_id!r}")
                        continue
                    if target_id == gid:
                        result.error(f"{rctx}: self-link to {gid}")
                    elif target_id not in syllabus_by_id:
                        result.error(f"{rctx}: target_id {target_id!r} not in syllabus.yaml")
                    else:
                        if target_id in seen_targets:
                            result.error(f"{rctx}: duplicate target_id {target_id!r}")
                        seen_targets.add(target_id)
                        internal_links[(cat, gid)].add(target_id)
                else:
                    if ext_level not in VALID_EXTERNAL_LEVELS:
                        result.error(
                            f"{rctx}: external target must declare level in {sorted(VALID_EXTERNAL_LEVELS)}, got {ext_level!r}"
                        )
                    if not isinstance(ext_label, str) or not ext_label.strip():
                        result.error(f"{rctx}: external target must declare non-empty 'label'")
                    else:
                        key = f"EXT:{ext_level}:{ext_label.strip()}"
                        if key in seen_targets:
                            result.error(f"{rctx}: duplicate external target {key}")
                        seen_targets.add(key)

                if not isinstance(distinction, str) or not distinction.strip():
                    result.error(f"{rctx}: missing non-empty 'distinction'")
                elif "\n" in distinction:
                    result.error(f"{rctx}: 'distinction' must be single-line")

                if cat == "look_alike":
                    if not isinstance(contrast, str) or not contrast.strip():
                        result.error(f"{rctx}: look_alike entry must include a non-empty 'contrast' pair")
                    elif "\n" in contrast:
                        result.error(f"{rctx}: 'contrast' must be single-line")

    # Reciprocity check across internal N4/N3 links
    for (cat, src), dsts in sorted(internal_links.items()):
        for dst in sorted(dsts):
            reverse = internal_links.get((cat, dst), set())
            if src not in reverse:
                src_label = syllabus_by_id.get(src, {}).get("label", "?")
                dst_label = syllabus_by_id.get(dst, {}).get("label", "?")
                result.error(
                    f"Asymmetric {cat} link: {src} ({src_label}) -> {dst} ({dst_label}) "
                    f"is missing reverse link {dst} -> {src}"
                )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Lint Japanese_JLPT_Grammar entries and related-map.yaml.")
    parser.add_argument("--file", type=Path, help="Lint a single entry YAML file.")
    parser.add_argument(
        "--check-related-map",
        nargs="?",
        const=DEFAULT_RELATED_MAP,
        type=Path,
        help="Validate .scratch/jlpt-grammar/related-map.yaml (reciprocity + target validity).",
    )
    parser.add_argument("--syllabus", type=Path, default=DEFAULT_SYLLABUS)
    parser.add_argument("--allow-notes", action="store_true", help="Allow non-empty user-owned Notes field.")
    parser.add_argument("--no-anki-render", action="store_true", help="Skip Anki native Collection render check.")
    parser.add_argument(
        "--require-anki-render",
        action="store_true",
        help="Abort if the anki Python package is unavailable.",
    )
    args = parser.parse_args()

    if args.require_anki_render and AnkiCollection is None:
        sys.exit("Error: --require-anki-render set, but 'anki' is not installed. Use tools/headless_import/.venv/bin/python.")

    syllabus_by_id = load_syllabus(args.syllabus)
    combined = LintResult()

    if args.check_related_map is not None:
        res = lint_related_map(args.check_related_map, syllabus_by_id)
        combined.errors.extend(res.errors)
        combined.warnings.extend(res.warnings)

    if args.file is not None or args.check_related_map is None:
        config_path = DEFAULT_ENTRIES_DIR / "entries-config.yaml"
        entries_config = yaml.safe_load(config_path.read_text(encoding="utf-8"))

        if args.file is not None:
            target_files = [args.file]
        else:
            target_files = sorted(
                p for p in DEFAULT_ENTRIES_DIR.glob("*.yaml") if p.name != "entries-config.yaml"
            )
            if not target_files and args.check_related_map is None:
                print("No entry YAML files found to lint.")
                return

        for fpath in target_files:
            res = lint_entry_file(
                fpath,
                syllabus_by_id,
                entries_config,
                allow_notes=args.allow_notes,
                run_anki_render=not args.no_anki_render,
            )
            combined.errors.extend(res.errors)
            combined.warnings.extend(res.warnings)

    for w in combined.warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for e in combined.errors:
        print(f"ERROR: {e}", file=sys.stderr)

    if combined.ok:
        print(f"OK (0 errors, {len(combined.warnings)} warnings)")
    else:
        print(f"FAILED ({len(combined.errors)} errors, {len(combined.warnings)} warnings)", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
