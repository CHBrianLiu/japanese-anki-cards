"""Human-readable sectioned table reports (default) and pure JSON formatting (--json)."""

from __future__ import annotations

import json
import shlex
import unicodedata
from pathlib import Path
from typing import Any


TRUNCATE_LIMIT = 72


def _display_width(text: str) -> int:
    width = 0
    for ch in text:
        if unicodedata.combining(ch):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def _pad(text: str, target_width: int) -> str:
    pad = max(0, target_width - _display_width(text))
    return text + (" " * pad)


def _truncate(text: str, *, full: bool) -> str:
    if full:
        return text
    single = text.replace("\r\n", "\n").replace("\n", "\\n")
    if _display_width(single) <= TRUNCATE_LIMIT:
        return single
    out: list[str] = []
    width = 0
    for ch in single:
        ch_w = 0 if unicodedata.combining(ch) else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1)
        if width + ch_w > TRUNCATE_LIMIT - 3:
            break
        out.append(ch)
        width += ch_w
    return "".join(out) + "..."


def _render_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    widths = [_display_width(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], _display_width(cell))
    lines = [
        "  " + "  ".join(_pad(h, widths[i]) for i, h in enumerate(headers)),
        "  " + "  ".join("-" * widths[i] for i in range(len(headers))),
    ]
    for row in rows:
        lines.append("  " + "  ".join(_pad(cell, widths[i]) for i, cell in enumerate(row)))
    return lines


def _short_path(raw: str, repo_root: Path | None) -> str:
    if repo_root is None:
        return raw
    try:
        return str(Path(raw).resolve().relative_to(repo_root.resolve()))
    except ValueError:
        return raw


def _format_target(target: dict[str, Any]) -> str:
    kind = target["kind"]
    name = target["name"]
    suffix = " (auto-selected)" if target.get("auto_selected") else ""
    label = "Sandbox" if kind == "sandbox" else "Desktop Profile"
    return f"{label}: {name}{suffix} ({target['collection']})"


def _approve_hint(argv: list[str] | None) -> str | None:
    if not argv:
        return None
    parts = [arg for arg in argv if arg != "--approve"]
    parts.append("--approve")
    return " ".join(shlex.quote(p) for p in parts)


def format_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False)


def format_error_json(message: str, report: dict[str, Any] | None, recovery: str) -> str:
    payload: dict[str, Any] = {"error": message, "recovery": recovery}
    if report is not None:
        payload["committed_progress"] = report
    return json.dumps(payload, indent=2, ensure_ascii=False)


def format_error_human(message: str, report: dict[str, Any] | None, recovery: str, *, repo_root: Path | None = None) -> str:
    lines = [f"Error: {message}"]
    if report:
        cmd = report.get("command")
        if cmd == "notes":
            committed_decks = [d["name"] for d in report.get("decks", []) if d.get("action") == "create" and d.get("id")]
            committed_notes = [n for n in report.get("notes", []) if n.get("action") in {"add", "update"}]
            if committed_decks or committed_notes:
                lines.append("")
                lines.append("Committed progress (already persisted — no rollback):")
                if committed_decks:
                    lines.append(f"  Created Decks: {', '.join(committed_decks)}")
                for note in committed_notes:
                    lines.append(
                        f"  - {note['note_type']} {note['id']} ({note['action']}, note_id={note.get('note_id')})"
                    )
        elif cmd == "note-types":
            committed_types = [t for t in report.get("note_types", []) if t.get("action") in {"create", "update"}]
            generated = report.get("generated_cards", [])
            if committed_types or generated:
                lines.append("")
                lines.append("Committed progress (already persisted — no rollback):")
                for item in committed_types:
                    lines.append(f"  - Note Type {item['note_type']}: {item['action']}")
                for gen in generated:
                    lines.append(
                        f"  - Generated Cards for {gen['note_type']} {gen['id']} (note_id={gen.get('note_id')}): "
                        + ", ".join(
                            f"{c['card_type']} -> {c['deck']['name']}" for c in gen.get("new_cards", [])
                        )
                    )
        elif cmd == "delete":
            col_del = report.get("collection_deletion", {})
            yaml_cln = report.get("yaml_cleanup", {})
            del_nids = col_del.get("deleted_note_ids", [])
            updated_files = yaml_cln.get("files_updated", [])
            pending_files = yaml_cln.get("files_pending", [])
            if del_nids or updated_files:
                lines.append("")
                lines.append("Committed progress (already persisted — no rollback):")
                lines.append(
                    f"  Collection deletion: {len(del_nids)} Note(s) deleted "
                    f"(verified={'yes' if col_del.get('verified') else 'NO'})"
                )
                lines.append(
                    f"  YAML cleanup: {len(updated_files)} file(s) updated, {len(pending_files)} file(s) pending"
                )
                for item in updated_files:
                    lines.append(f"    updated: {_short_path(item['file'], repo_root)} ({', '.join(item['ids'])})")
                for pending in pending_files:
                    lines.append(f"    pending: {_short_path(pending, repo_root)}")
    lines.append("")
    lines.append(f"Next step: {recovery}")
    return "\n".join(lines)


def format_report_human(
    report: dict[str, Any],
    *,
    full: bool = False,
    argv: list[str] | None = None,
    repo_root: Path | None = None,
) -> str:
    cmd = report.get("command")
    if cmd == "notes":
        return _format_notes(report, full=full, argv=argv, repo_root=repo_root)
    if cmd == "note-types":
        return _format_note_types(report, argv=argv)
    if cmd == "delete":
        return _format_delete(report, argv=argv, repo_root=repo_root)
    if cmd == "sandbox-create":
        return _format_sandbox_create(report)
    return format_json(report)


def _format_notes(
    report: dict[str, Any],
    *,
    full: bool,
    argv: list[str] | None,
    repo_root: Path | None,
) -> str:
    is_apply = report["mode"] == "apply"
    decks = report.get("decks", [])
    notes = report.get("notes", [])

    adds = [n for n in notes if n["action"] == "add"]
    updates = [n for n in notes if n["action"] == "update"]
    unchanged = [n for n in notes if n["action"] == "unchanged"]
    skipped_del = [n for n in notes if n["action"] == "skipped_delete_tagged"]
    decks_to_create = [d for d in decks if d["action"] == "create"]
    has_changes = bool(adds or updates or decks_to_create)

    status = (
        "APPLIED (persisted & verified)"
        if is_apply
        else ("DRY-RUN (no changes needed)" if not has_changes else "DRY-RUN (rehearsed on disposable copy; target untouched)")
    )
    lines = [
        f"=== Headless Import: notes [{status}] ===",
        _format_target(report["target"]),
        f"Summary: {len(adds)} add, {len(updates)} update, {len(unchanged)} unchanged"
        + (f", {len(skipped_del)} skipped (REPO_DELETE)" if skipped_del else "")
        + f" | Decks: {len(decks_to_create)} to create, {len(decks) - len(decks_to_create)} existing",
    ]

    if decks:
        lines.append("")
        lines.append("Decks:")
        deck_rows: list[list[str]] = []
        for d in decks:
            action_label = "CREATE" if d["action"] == "create" else "existing"
            details = (
                "will create: " + ", ".join(d["will_create"])
                if d["action"] == "create" and not is_apply
                else (f"id={d['id']}" if d.get("id") is not None else "-")
            )
            deck_rows.append([d["name"], action_label, details])
        lines.extend(_render_table(["Deck", "Status", "Details"], deck_rows))

    changed_or_skipped = [n for n in notes if n["action"] != "unchanged"]
    if changed_or_skipped:
        lines.append("")
        lines.append("Note Changes:")
        note_rows: list[list[str]] = []
        for n in changed_or_skipped:
            new_cards = n.get("new_cards") or []
            if new_cards:
                cards_str = ", ".join(f"{c['card_type']}->{c['deck']['name']}" for c in new_cards)
            elif n.get("new_cards_deck"):
                cards_str = f"new -> {n['new_cards_deck']['resolved']}"
            else:
                cards_str = "-"
            note_rows.append([n["note_type"], n["id"], n["action"], n["deck"], cards_str])
        lines.extend(_render_table(["Note Type", "ID", "Action", "YAML Deck", "New Cards"], note_rows))

        lines.append("")
        lines.append("Field & Tag Diffs:" + (" (full)" if full else " (use --full for untruncated values)"))
        for n in changed_or_skipped:
            if n["action"] == "skipped_delete_tagged":
                lines.append(
                    f"  - {n['note_type']} {n['id']} ({_short_path(n['source_file'], repo_root)}): "
                    "skipped creation (tagged REPO_DELETE and absent from Collection; run `delete --approve` to clean up YAML)"
                )
                continue
            lines.append(f"  - {n['note_type']} {n['id']} [{n['action']}]:")
            for fname, diff in n.get("fields", {}).items():
                if n["action"] == "add":
                    lines.append(f"      {fname}: + {_truncate(diff['after'], full=full)}")
                else:
                    lines.append(f"      {fname}:")
                    lines.append(f"        - {_truncate(diff['before'], full=full)}")
                    lines.append(f"        + {_truncate(diff['after'], full=full)}")
            if n.get("tags_added"):
                lines.append(f"      Tags (+): {' '.join(n['tags_added'])}")
            if n.get("tags_removed"):
                lines.append(f"      Tags (-): {' '.join(n['tags_removed'])}")
    else:
        lines.append("")
        lines.append("No Note changes.")

    if not is_apply and has_changes:
        hint = _approve_hint(argv)
        lines.append("")
        lines.append(f"Next step: {hint}" if hint else "Next step: rerun with --approve to apply.")
    return "\n".join(lines)


def _format_note_types(report: dict[str, Any], *, argv: list[str] | None) -> str:
    is_apply = report["mode"] == "apply"
    items = report.get("note_types", [])
    has_changes = any(i["action"] != "unchanged" for i in items)
    status = (
        "APPLIED (persisted & verified)"
        if is_apply
        else ("DRY-RUN (no changes needed)" if not has_changes else "DRY-RUN (rehearsed on disposable copy; target untouched)")
    )
    lines = [
        f"=== Headless Import: note-types [{status}] ===",
        _format_target(report["target"]),
    ]

    rows: list[list[str]] = []
    unrelated_warnings: list[str] = []
    for item in items:
        tmpls = ", ".join(item["templates_changed"]) if item["templates_changed"] else "-"
        css = "yes" if item["styling_changed"] else "no"
        affected = f"{item['existing_managed_notes']} managed / {item['existing_unrelated_notes']} unrelated"
        new_cards = f"{item['managed_new_cards']} managed / {item['unrelated_new_cards']} unrelated"
        rows.append([item["note_type"], item["action"], tmpls, css, affected, new_cards])
        if item["action"] == "update" and item["existing_unrelated_notes"] > 0:
            unrelated_warnings.append(
                f"  ! Shared update to '{item['note_type']}' affects {item['existing_unrelated_notes']} "
                f"unrelated Note(s) outside repository YAML"
                + (
                    f" and generates {item['unrelated_new_cards']} new Card(s) for them."
                    if item["unrelated_new_cards"]
                    else "."
                )
            )
    lines.append("")
    lines.extend(
        _render_table(
            ["Note Type", "Action", "Templates", "CSS", "Affected Notes", "New Cards"],
            rows,
        )
    )

    if unrelated_warnings:
        lines.append("")
        lines.append("Shared Note Type Impact:")
        lines.extend(unrelated_warnings)

    generated = report.get("generated_cards", [])
    if generated:
        lines.append("")
        lines.append("Newly Generated Managed Cards:")
        gen_rows: list[list[str]] = []
        for g in generated:
            deck_str = (
                ", ".join(f"{c['card_type']}->{c['deck']['name']}" for c in g.get("new_cards", []))
                if g.get("new_cards")
                else (g["new_cards_deck"]["resolved"] if g.get("new_cards_deck") else "-")
            )
            gen_rows.append([g["note_type"], g["id"], deck_str])
        lines.extend(_render_table(["Note Type", "ID", "Placement"], gen_rows))

    if not is_apply and has_changes:
        hint = _approve_hint(argv)
        lines.append("")
        lines.append(f"Next step: {hint}" if hint else "Next step: rerun with --approve to apply.")
    return "\n".join(lines)


def _format_delete(
    report: dict[str, Any],
    *,
    argv: list[str] | None,
    repo_root: Path | None,
) -> str:
    is_apply = report["mode"] == "apply"
    col_del = report["collection_deletion"]
    yaml_cln = report["yaml_cleanup"]
    cands = col_del.get("candidates", [])
    already = yaml_cln.get("already_deleted_in_collection", [])
    unmatched = report.get("skipped_unmatched_collection_notes", [])
    planned_files = yaml_cln.get("planned_files", [])
    has_changes = bool(cands or already)

    status = (
        "APPLIED (Collection verified, then YAML cleaned up)"
        if is_apply
        else ("DRY-RUN (nothing to delete)" if not has_changes else "DRY-RUN (rehearsed on disposable copy; target & YAML untouched)")
    )
    lines = [
        f"=== Headless Import: delete [{status}] ===",
        _format_target(report["target"]),
        f"Tag: {report['tag']} | Collection Notes to delete: {len(cands)} | "
        f"YAML-only cleanup (already absent in Collection): {len(already)} | "
        f"Skipped unmatched Collection Notes: {len(unmatched)}",
    ]

    lines.append("")
    lines.append(
        "1. Collection Deletion"
        + (" [VERIFIED]" if is_apply and col_del.get("verified") else " [PLANNED]")
        + ":"
    )
    if cands:
        rows: list[list[str]] = []
        for c in cands:
            decks_str = ", ".join(sorted({card["deck"]["name"] for card in c["cards"]}))
            cross = f"YES ({len(c['outside_selected_deck_cards'])})" if c["outside_selected_deck_cards"] else "no"
            rows.append([c["note_type"], c["id"], str(c["note_id"]), str(len(c["cards"])), decks_str, cross])
        lines.extend(_render_table(["Note Type", "ID", "Note ID", "Cards", "Card Decks", "Cross-Deck"], rows))
    else:
        lines.append("  None.")

    lines.append("")
    lines.append("2. YAML Cleanup (runs only after Collection deletion is verified):")
    if planned_files:
        file_rows: list[list[str]] = []
        updated_map = {item["file"]: item["ids"] for item in yaml_cln.get("files_updated", [])}
        for item in planned_files:
            f_str = _short_path(item["file"], repo_root)
            f_status = "updated" if item["file"] in updated_map else ("pending" if is_apply else "planned")
            file_rows.append([f_str, f_status, ", ".join(item["ids"])])
        lines.extend(_render_table(["YAML File", "Status", "Entry IDs"], file_rows))
        if already:
            lines.append(
                "  Note: "
                + ", ".join(f"{a['note_type']} {a['id']}" for a in already)
                + " already absent from Collection (YAML cleanup only)."
            )
    else:
        lines.append("  None.")

    if unmatched:
        lines.append("")
        lines.append("Skipped Unmatched Collection Notes (NOT deleted — no matching YAML entry):")
        u_rows = [
            [str(u["note_id"]), u["note_type"], _truncate(u["first_field"], full=False), ", ".join(u["decks"])]
            for u in unmatched
        ]
        lines.extend(_render_table(["Note ID", "Note Type", "First Field", "Decks"], u_rows))

    if not is_apply and has_changes:
        hint = _approve_hint(argv)
        lines.append("")
        lines.append(f"Next step: {hint}" if hint else "Next step: rerun with --approve to delete and clean up YAML.")
    return "\n".join(lines)


def _format_sandbox_create(report: dict[str, Any]) -> str:
    lines = [
        "=== Headless Import: sandbox create [READY] ===",
        f"Sandbox:    {report['sandbox']}",
        f"Collection: {report['collection']}",
        f"Versions:   Desktop {report['desktop_version']} / anki package {report['package_version']}",
        f"Note Type:  {report['note_type']} ({', '.join(report['ordinary_fields'])})",
        "Decks:      " + ", ".join(f"{d['name']} (id={d['id']})" for d in report["deck_candidates"]),
    ]
    return "\n".join(lines)
