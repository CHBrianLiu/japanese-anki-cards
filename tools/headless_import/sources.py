"""Repository source loading, validation, selection, and safe YAML entry cleanup."""

from __future__ import annotations

import hashlib
import html
import os
import re
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import yaml


VALID_FORMATS = {None, "html_list"}
SPECIAL_TEMPLATE_FIELDS = {"FrontSide", "Tags", "Type", "Deck", "Subdeck", "Card", "CardFlag"}


class StrictLoader(yaml.SafeLoader):
    """YAML SafeLoader that rejects duplicate mapping keys."""


def _construct_strict_mapping(loader: yaml.SafeLoader, node: yaml.MappingNode) -> dict[Any, Any]:
    result: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        if key in result:
            raise ValueError(f"Duplicate YAML key {key!r} at line {key_node.start_mark.line + 1}")
        result[key] = loader.construct_object(value_node, deep=True)
    return result


StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_strict_mapping,
)


def render_html_list(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, list):
        raise ValueError("Fields with format 'html_list' must be a YAML list or null.")
    if not value:
        return ""
    items: list[str] = []
    for item in value:
        if isinstance(item, str):
            text = item.strip().replace("\r\n", "\n").replace("\n", " ")
            if not text:
                raise ValueError("html_list string item must not be empty.")
            items.append(f"<li>{text}</li>")
        elif isinstance(item, dict):
            unknown = set(item) - {"grammar", "level", "note", "contrast"}
            if unknown:
                raise ValueError(f"Unknown keys in html_list item: {sorted(unknown)}")
            grammar, note = item.get("grammar"), item.get("note")
            if not isinstance(grammar, str) or not grammar.strip():
                raise ValueError("html_list item missing non-empty 'grammar'.")
            if not isinstance(note, str) or not note.strip():
                raise ValueError("html_list item missing non-empty 'note'.")
            parts = [f"<b>{html.escape(grammar.strip(), quote=False)}</b>"]
            level = item.get("level")
            if level is not None and str(level).strip():
                parts.append(f" ({html.escape(str(level).strip(), quote=False)})")
            note_clean = note.strip().replace("\r\n", "\n").replace("\n", " ")
            parts.append(f" — {html.escape(note_clean, quote=False)}")
            contrast = item.get("contrast")
            if contrast is not None and str(contrast).strip():
                contrast_clean = str(contrast).strip().replace("\r\n", "\n").replace("\n", " ")
                parts.append(f" <em>Contrast:</em> {html.escape(contrast_clean, quote=False)}")
            items.append(f"<li>{''.join(parts)}</li>")
        else:
            raise ValueError("html_list items must be strings or mappings.")
    return f"<ul>{''.join(items)}</ul>"


def normalize_field_value(value: Any, field_format: str | None = None) -> str:
    if field_format == "html_list":
        return render_html_list(value)
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        raise ValueError("Ordinary Field values must be scalars, not lists or mappings.")
    return str(value).strip().replace("\r\n", "\n").replace("\n", "<br>")


class _MediaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.names: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"img", "audio", "video", "source"}:
            for key, value in attrs:
                if key in {"src", "poster"} and value:
                    self.names.add(value)


def media_references(text: str, *, styles: bool = False) -> set[str]:
    parser = _MediaParser()
    parser.feed(text)
    names = parser.names | set(re.findall(r"\[sound:([^\]]+)\]", text))
    if styles:
        cleaned = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
        names.update(
            match.group(2).strip()
            for match in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", cleaned, re.IGNORECASE)
        )
        names.update(re.findall(r"@import\s+['\"]([^'\"]+)['\"]", cleaned, re.IGNORECASE))
        names = {name for name in names if name and not name.lower().startswith("data:")}
    return names


def validate_deck_name(deck: Any, context: str) -> str:
    if not isinstance(deck, str) or not deck.strip() or deck != deck.strip():
        raise ValueError(f"{context}: missing or invalid target Deck")
    if any(not part.strip() or part != part.strip() for part in deck.split("::")):
        raise ValueError(f"{context}: invalid hierarchical Deck name")
    return deck


def deck_matches_hierarchy(deck_name: str, selected_decks: set[str]) -> bool:
    return any(deck_name == target or deck_name.startswith(f"{target}::") for target in selected_decks)


def deck_hierarchy_ancestors(deck_name: str) -> list[str]:
    parts = deck_name.split("::")
    return ["::".join(parts[:idx]) for idx in range(1, len(parts) + 1)]


def discover_note_type_names(repo_root: Path) -> list[str]:
    note_types_dir = repo_root / "note-types"
    if not note_types_dir.is_dir():
        return []
    return sorted(
        p.name
        for p in note_types_dir.iterdir()
        if p.is_dir() and (p / "note-type.md").is_file()
    )


def validate_note_type_names(names: list[str]) -> list[str]:
    unique = sorted(set(names))
    if any(not name or Path(name).name != name or name in (".", "..") for name in unique):
        raise ValueError("Note Type must be a directory name")
    return unique


def _decode_captured(path: Path, captured: dict[Path, bytes] | None) -> str:
    if captured is None:
        return path.read_text(encoding="utf-8")
    return captured[path].decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def capture_note_type_files(repo_root: Path, names: list[str]) -> tuple[dict[Path, bytes], str]:
    """Read and hash all repository files for the given Note Types from a single capture."""
    digest = hashlib.sha256()
    captured: dict[Path, bytes] = {}
    for name in validate_note_type_names(names):
        nt_dir = repo_root / "note-types" / name
        if not nt_dir.is_dir():
            raise ValueError(f"Unknown Note Type directory: {name}")
        files: list[Path] = [nt_dir / "note-type.md", nt_dir / "style.css"]
        files += sorted((nt_dir / "entries").glob("*.yaml"))
        files += sorted((nt_dir / "card-types").glob("*/front.html"))
        files += sorted((nt_dir / "card-types").glob("*/back.html"))
        for path in files:
            resolved = path.resolve()
            raw = resolved.read_bytes()
            captured[resolved] = raw
            digest.update(str(path.relative_to(repo_root)).encode("utf-8"))
            digest.update(hashlib.sha256(raw).digest())
    return captured, digest.hexdigest()


def load_note_type_source(
    note_type_dir: Path,
    *,
    captured: dict[Path, bytes] | None = None,
    selected_entry_files: set[Path] | None = None,
    include_entries: bool = True,
) -> dict[str, Any]:
    """Load and validate a Note Type schema, Templates, CSS, and entry YAML files.

    When `selected_entry_files` is given, duplicate custom-ID validation still runs
    across ALL entry YAML files of the Note Type, while `entries` and `entry_media`
    contain only the selected files' entries.
    """
    nt_dir = note_type_dir.resolve()
    note_type = nt_dir.name
    read = lambda p: _decode_captured(p.resolve(), captured)

    config_path = nt_dir / "entries" / "entries-config.yaml"
    config = yaml.load(read(config_path), Loader=StrictLoader)
    schema = read(nt_dir / "note-type.md")
    field_names = re.findall(r"^\|\s*\d+\s*\|\s*`([^`]+)`", schema, re.MULTILINE)
    if not isinstance(config, dict) or config.get("notetype") != note_type or not field_names or "Tags" in field_names:
        raise ValueError("Schema must declare ordinary Fields separately from native Tags.")
    columns = [field["name"] for field in config["fields"]]
    if (
        not columns
        or columns[0] != field_names[0]
        or columns.count("Tags") > 1
        or [name for name in columns if name != "Tags"] != field_names
    ):
        raise ValueError("Legacy config ordinary Field order does not match schema.")
    required = {field["name"] for field in config["fields"] if field["required"] and field["name"] != "Tags"}
    formats: dict[str, str | None] = {}
    for field in config["fields"]:
        fmt = field.get("format")
        if fmt not in VALID_FORMATS:
            raise ValueError(f"Unsupported field format {fmt!r} for {field['name']}")
        if fmt is not None:
            formats[field["name"]] = fmt

    card_section = schema.split("## Card Types\n", 1)[1].split("\n## ", 1)[0]
    card_types = re.findall(r"^\d+\.\s+\*\*([A-Za-z0-9_]+)", card_section, re.MULTILINE)
    actual_card_types = {path.name for path in (nt_dir / "card-types").iterdir() if path.is_dir()}
    if not card_types or len(card_types) != len(set(card_types)) or set(card_types) != actual_card_types:
        raise ValueError("Documented Card Types must match Template directories in stable order")

    templates: list[dict[str, str]] = []
    template_media: set[str] = set()
    for name in card_types:
        directory = nt_dir / "card-types" / name
        template = {
            "name": name,
            "qfmt": read(directory / "front.html"),
            "afmt": read(directory / "back.html"),
        }
        for text in (template["qfmt"], template["afmt"]):
            references = re.findall(r"{{\s*[#^/]?\s*([^{}]+?)\s*}}", text)
            referenced_fields = {reference.split(":")[-1].strip() for reference in references}
            unknown = referenced_fields - set(field_names) - SPECIAL_TEMPLATE_FIELDS
            if unknown:
                raise ValueError(f"{name}: undeclared Template Fields {sorted(unknown)}")
            media_refs = media_references(text, styles=True)
            if any("{{" in ref or "}}" in ref for ref in media_refs):
                raise ValueError(f"{name}: Dynamic Template media references are unsupported")
            template_media.update(media_refs)
        templates.append(template)

    css = read(nt_dir / "style.css")
    template_media.update(media_references(css, styles=True))

    all_entries: list[dict[str, Any]] = []
    selected_entries: list[dict[str, Any]] = []
    entry_media: set[str] = set()
    all_entry_media: set[str] = set()
    entry_files_meta: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if include_entries:
        if captured is None:
            yaml_paths = sorted((nt_dir / "entries").glob("*.yaml"))
        else:
            yaml_paths = sorted(
                p for p in captured if p.parent == (nt_dir / "entries").resolve() and p.suffix == ".yaml"
            )

        selected_resolved = {p.resolve() for p in selected_entry_files} if selected_entry_files is not None else None

        for path in yaml_paths:
            resolved_path = path.resolve()
            if resolved_path.name == "entries-config.yaml":
                continue
            raw = read(resolved_path)
            data = yaml.load(raw, Loader=StrictLoader)
            if not isinstance(data, dict) or data.get("notetype") != note_type:
                raise ValueError(f"{resolved_path.name}: incorrect Note Type")
            deck = validate_deck_name(data.get("deck"), resolved_path.name)
            rows = data.get("entries")
            if not isinstance(rows, list):
                raise ValueError(f"{resolved_path.name}: expected entries list")
            is_selected = selected_resolved is None or resolved_path in selected_resolved
            entry_files_meta.append({"path": resolved_path, "deck": deck, "selected": is_selected})

            if not rows:
                continue

            node = yaml.compose(raw, Loader=StrictLoader)
            entry_nodes = next(value for key, value in node.value if key.value == "entries")
            for row, row_node in zip(rows, entry_nodes.value):
                if not isinstance(row, dict):
                    raise ValueError(f"{resolved_path.name}: entry must be a mapping")
                unknown = set(row) - set(field_names) - {"Tags"}
                if unknown:
                    raise ValueError(f"{resolved_path.name}: unknown Fields {sorted(unknown)}")
                custom_id = row.get(field_names[0])
                id_node = next((v for k, v in row_node.value if k.value == field_names[0]), None)
                if (
                    not isinstance(custom_id, str)
                    or not custom_id.strip()
                    or custom_id != custom_id.strip()
                    or id_node is None
                    or id_node.style not in {"'", '"'}
                ):
                    raise ValueError(f"{resolved_path.name}: stable ID must be a quoted nonempty trimmed string")
                if custom_id in seen_ids:
                    raise ValueError(f"{resolved_path.name}: duplicate stable ID {custom_id}")
                seen_ids.add(custom_id)
                for req_name in required:
                    if not normalize_field_value(row.get(req_name), formats.get(req_name)):
                        raise ValueError(f"{resolved_path.name}, {custom_id}: required {req_name} is empty")
                tags = row.get("Tags")
                if tags is not None and not isinstance(tags, str):
                    raise ValueError(f"{resolved_path.name}, {custom_id}: Tags must be a string or null")
                values = [normalize_field_value(row.get(fname), formats.get(fname)) for fname in field_names]
                row_media: set[str] = set()
                for text in values:
                    row_media.update(media_references(text, styles=True))
                all_entry_media.update(row_media)
                entry_obj = {
                    "id": custom_id,
                    "fields": values,
                    "tags": (tags or "").split(),
                    "deck": deck,
                    "source_file": resolved_path,
                }
                all_entries.append(entry_obj)
                if is_selected:
                    entry_media.update(row_media)
                    selected_entries.append(entry_obj)

    return {
        "name": note_type,
        "dir": nt_dir,
        "fields": field_names,
        "id_field": field_names[0],
        "templates": templates,
        "css": css,
        "entries": selected_entries,
        "all_entries": all_entries,
        "entry_files": entry_files_meta,
        "entry_media": entry_media,
        "template_media": template_media,
        "media": template_media | all_entry_media,
    }


def resolve_entry_selection(
    repo_root: Path,
    *,
    files: list[Path] | None = None,
    note_types: list[str] | None = None,
    decks: list[str] | None = None,
) -> tuple[list[str], dict[str, set[Path]]]:
    """Resolve --file, --note-type, and --deck selectors into Note Types and per-Note-Type entry files.

    Returns (ordered_note_type_names, selected_files_by_note_type).
    """
    if not files and not note_types and not decks:
        raise ValueError("Select at least one --file, --note-type, or --deck")

    selected_by_nt: dict[str, set[Path]] = {}
    note_types_root = (repo_root / "note-types").resolve()

    if files:
        for raw_file in files:
            path = raw_file if raw_file.is_absolute() else (Path.cwd() / raw_file)
            if not path.is_file() and not raw_file.is_absolute():
                alt = repo_root / raw_file
                if alt.is_file():
                    path = alt
            resolved = path.resolve()
            if not resolved.is_file():
                raise ValueError(f"Entry YAML file does not exist: {raw_file}")
            if resolved.name == "entries-config.yaml" or resolved.suffix != ".yaml":
                raise ValueError(f"Expected a Note entry YAML file, not: {raw_file}")
            try:
                rel = resolved.relative_to(note_types_root)
            except ValueError as exc:
                raise ValueError(f"Entry file must live under note-types/<NoteType>/entries/: {raw_file}") from exc
            if len(rel.parts) != 3 or rel.parts[1] != "entries":
                raise ValueError(f"Entry file must live under note-types/<NoteType>/entries/: {raw_file}")
            nt_name = rel.parts[0]
            selected_by_nt.setdefault(nt_name, set()).add(resolved)

    if note_types:
        for nt_name in validate_note_type_names(note_types):
            nt_dir = note_types_root / nt_name
            if not nt_dir.is_dir():
                raise ValueError(f"Unknown Note Type: {nt_name}")
            yaml_files = [
                p.resolve() for p in sorted((nt_dir / "entries").glob("*.yaml")) if p.name != "entries-config.yaml"
            ]
            selected_by_nt.setdefault(nt_name, set()).update(yaml_files)

    if decks:
        validated_decks = {validate_deck_name(d, "--deck") for d in decks}
        matched_decks: set[str] = set()
        for nt_name in discover_note_type_names(repo_root):
            entries_dir = note_types_root / nt_name / "entries"
            if not entries_dir.is_dir():
                continue
            for yaml_path in sorted(entries_dir.glob("*.yaml")):
                if yaml_path.name == "entries-config.yaml":
                    continue
                data = yaml.load(yaml_path.read_text(encoding="utf-8"), Loader=StrictLoader)
                if not isinstance(data, dict):
                    continue
                file_deck = data.get("deck")
                if isinstance(file_deck, str) and deck_matches_hierarchy(file_deck, validated_decks):
                    selected_by_nt.setdefault(nt_name, set()).add(yaml_path.resolve())
                    for requested in validated_decks:
                        if file_deck == requested or file_deck.startswith(f"{requested}::"):
                            matched_decks.add(requested)
        unmatched = sorted(validated_decks - matched_decks)
        if unmatched:
            raise ValueError(f"No repository YAML entry files match --deck: {', '.join(unmatched)}")

    ordered_names = sorted(selected_by_nt)
    return ordered_names, selected_by_nt


def compute_yaml_removal(raw_text: str, id_field: str, ids_to_remove: set[str]) -> tuple[str, list[str]]:
    """Remove specific entries by exact ID from a YAML entry file while preserving formatting.

    Returns (updated_text, removed_ids_in_file_order).
    Allows removing the final entry, producing `entries: []`.
    """
    if not ids_to_remove:
        return raw_text, []

    node = yaml.compose(raw_text, Loader=StrictLoader)
    if not isinstance(node, yaml.MappingNode):
        raise ValueError("Expected YAML mapping at top level")

    entries_pair = next(((k, v) for k, v in node.value if k.value == "entries"), None)
    if entries_pair is None or not isinstance(entries_pair[1], yaml.SequenceNode):
        raise ValueError("Expected 'entries' sequence in YAML file")

    entries_key_node, entries_seq_node = entries_pair
    items = entries_seq_node.value
    if not items:
        return raw_text, []

    lines = raw_text.splitlines(keepends=True)
    # Find each list item's starting line (the line containing the leading `- `).
    item_ids: list[str] = []
    item_starts: list[int] = []
    for item_node in items:
        if not isinstance(item_node, yaml.MappingNode):
            raise ValueError("Expected mapping for each entry item")
        id_val_node = next((v for k, v in item_node.value if k.value == id_field), None)
        if id_val_node is None or not isinstance(id_val_node, yaml.ScalarNode):
            raise ValueError(f"Entry missing scalar ID field {id_field}")
        item_ids.append(id_val_node.value)
        # Walk upward from item's first key line if `-` is on its own preceding line,
        # otherwise the `-` is on item_node.start_mark.line.
        start_line = item_node.start_mark.line
        while start_line > entries_key_node.end_mark.line and not lines[start_line].lstrip().startswith("-"):
            start_line -= 1
        item_starts.append(start_line)

    # Determine the end line of the entries sequence (exclusive).
    # If another top-level key follows `entries`, stop before it; else end of file.
    seq_end_line = len(lines)
    for k_node, _v_node in node.value:
        if k_node.start_mark.line > entries_key_node.start_mark.line:
            seq_end_line = min(seq_end_line, k_node.start_mark.line)

    removed_ids: list[str] = []
    remove_indices: set[int] = set()
    for idx, entry_id in enumerate(item_ids):
        if entry_id in ids_to_remove:
            remove_indices.add(idx)
            removed_ids.append(entry_id)

    if not remove_indices:
        return raw_text, []

    if len(remove_indices) == len(items):
        # All entries removed: replace `entries:` block with `entries: []\n`.
        key_line = entries_key_node.start_mark.line
        indent = lines[key_line][: len(lines[key_line]) - len(lines[key_line].lstrip())]
        new_lines = lines[:key_line] + [f"{indent}entries: []\n"] + lines[seq_end_line:]
    else:
        ranges_to_drop: list[tuple[int, int]] = []
        for idx in sorted(remove_indices):
            start = item_starts[idx]
            end = item_starts[idx + 1] if idx + 1 < len(items) else seq_end_line
            # Avoid deleting trailing comments belonging to the next top-level section
            # or standalone trailing blank lines if removing the last item.
            if idx + 1 == len(items):
                while end > start and not lines[end - 1].strip():
                    end -= 1
            ranges_to_drop.append((start, end))

        keep = [True] * len(lines)
        for start, end in ranges_to_drop:
            for line_idx in range(start, end):
                keep[line_idx] = False
        new_lines = [line for line, flag in zip(lines, keep) if flag]

    updated = "".join(new_lines)
    # Verify updated YAML parses strictly before returning.
    parsed = yaml.load(updated, Loader=StrictLoader)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("entries"), list):
        raise ValueError("YAML removal produced invalid YAML structure")
    return updated, removed_ids


def write_text_atomic(path: Path, content: str) -> None:
    """Atomically replace a file's contents in the same directory."""
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
