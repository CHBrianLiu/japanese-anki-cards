#!/usr/bin/env python3
"""Unified headless Anki CLI: notes, note-types, delete, and sandbox management."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

# Ensure sibling imports work whether invoked as `python tools/headless_import/cli.py`
# or `python -m headless_import`.
_TOOL_DIR = Path(__file__).resolve().parent
if str(_TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOL_DIR))

from engine import DEFAULT_DELETE_TAG, run_delete, run_note_types, run_notes
from reporting import format_error_human, format_error_json, format_json, format_report_human
from targets import create_sandbox


def _add_common_target_args(parser: argparse.ArgumentParser) -> None:
    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--sandbox",
        metavar="NAME",
        help="Tool-created sandbox-* folder under tools/headless_import/.local/",
    )
    target.add_argument(
        "--profile",
        metavar="NAME",
        help="Anki Desktop Profile name (defaults to Anki Desktop's auto-opened Profile when omitted)",
    )
    parser.add_argument(
        "--anki-app",
        type=Path,
        default=Path("/Applications/Anki.app"),
        help="Anki Desktop app bundle used for version verification",
    )
    parser.add_argument(
        "--anki-base",
        type=Path,
        default=None,
        help="Override Anki2 base data directory (for isolated Profile resolution tests)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Emit pure machine-readable JSON on stdout (and JSON errors on stderr)",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Show untruncated Field diffs in human-readable output",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Headless YAML-to-Anki Collection manager (dry-run by default; pass --approve to apply).",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    # notes
    p_notes = sub.add_parser(
        "notes",
        help="Preview (default) or apply (--approve) YAML Note entries and auto-create missing normal Decks.",
    )
    _add_common_target_args(p_notes)
    p_notes.add_argument("--file", action="append", type=Path, dest="files", help="Entry YAML file (repeatable)")
    p_notes.add_argument("--note-type", action="append", dest="note_types", help="Repository Note Type name (repeatable)")
    p_notes.add_argument("--deck", action="append", dest="decks", help="YAML Deck name or parent hierarchy (repeatable)")
    p_notes.add_argument("--approve", action="store_true", help="Rehearse latest state and apply changes")

    # note-types
    p_types = sub.add_parser(
        "note-types",
        help="Preview (default) or apply (--approve) Note Type creation, retained Templates, and shared style.css.",
    )
    _add_common_target_args(p_types)
    p_types.add_argument("--note-type", action="append", required=True, dest="note_types", help="Repository Note Type name (repeatable)")
    p_types.add_argument("--approve", action="store_true", help="Rehearse latest state and apply changes")

    # delete
    p_del = sub.add_parser(
        "delete",
        help="Preview (default) or apply (--approve) Collection-first tagged Note deletion, then YAML cleanup.",
    )
    _add_common_target_args(p_del)
    p_del.add_argument("--deck", action="append", dest="decks", help="Deck name or parent hierarchy (repeatable)")
    p_del.add_argument("--file", action="append", type=Path, dest="files", help="Entry YAML file (repeatable)")
    p_del.add_argument("--note-type", action="append", dest="note_types", help="Repository Note Type name (repeatable)")
    p_del.add_argument("--tag", default=DEFAULT_DELETE_TAG, help=f"Deletion tag (default: {DEFAULT_DELETE_TAG})")
    p_del.add_argument(
        "--allow-cross-deck-cards",
        action="store_true",
        help="Allow deleting matched Notes that also have Cards outside the selected --deck scope",
    )
    p_del.add_argument("--approve", action="store_true", help="Delete from Collection, verify, then remove YAML entries")

    # sandbox
    p_sb = sub.add_parser("sandbox", help="Manage tool-created sandbox Collections.")
    sb_sub = p_sb.add_subparsers(dest="sandbox_action", required=True)
    p_sb_create = sb_sub.add_parser("create", help="Create a fresh synthetic sandbox Collection.")
    p_sb_create.add_argument("--anki-app", type=Path, default=Path("/Applications/Anki.app"))
    p_sb_create.add_argument("--json", action="store_true", dest="json_output")

    return parser


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv if argv is None else ["cli.py", *argv])
    parser = build_parser()
    args = parser.parse_args(argv)
    tool_dir = Path(__file__).resolve().parent
    repo_root = tool_dir.parents[1]
    local_root = tool_dir / ".local"

    report: dict[str, Any] = {}
    try:
        if args.subcommand == "sandbox" and args.sandbox_action == "create":
            result = create_sandbox(local_root, args.anki_app)
            result["command"] = "sandbox-create"
        elif args.subcommand == "notes":
            result = run_notes(
                repo_root=repo_root,
                local_root=local_root,
                anki_app=args.anki_app,
                sandbox_name=args.sandbox,
                profile_name=args.profile,
                anki_base=args.anki_base,
                files=args.files,
                note_types=args.note_types,
                decks=args.decks,
                approve=args.approve,
                report=report,
            )
        elif args.subcommand == "note-types":
            result = run_note_types(
                repo_root=repo_root,
                local_root=local_root,
                anki_app=args.anki_app,
                sandbox_name=args.sandbox,
                profile_name=args.profile,
                anki_base=args.anki_base,
                note_types=args.note_types,
                approve=args.approve,
                report=report,
            )
        elif args.subcommand == "delete":
            result = run_delete(
                repo_root=repo_root,
                local_root=local_root,
                anki_app=args.anki_app,
                sandbox_name=args.sandbox,
                profile_name=args.profile,
                anki_base=args.anki_base,
                tag=args.tag,
                files=args.files,
                note_types=args.note_types,
                decks=args.decks,
                allow_cross_deck_cards=args.allow_cross_deck_cards,
                approve=args.approve,
                report=report,
            )
        else:
            raise ValueError(f"Unsupported subcommand: {args.subcommand}")

        if args.json_output:
            print(format_json(result))
        else:
            print(
                format_report_human(
                    result,
                    full=getattr(args, "full", False),
                    argv=raw_argv,
                    repo_root=repo_root,
                )
            )
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        recovery = (
            "Rerun `delete` to inspect remaining cleanup and `--approve` to finish safely without recreating deleted Notes."
            if report.get("command") == "delete" and report.get("collection_deletion", {}).get("verified")
            else "Inspect the error and any committed progress above, fix the cause, and rerun a fresh dry-run before applying. No rollback or restoration was attempted."
        )
        if getattr(args, "json_output", False):
            print(format_error_json(str(exc), report or None, recovery), file=sys.stderr)
        else:
            print(format_error_human(str(exc), report or None, recovery, repo_root=repo_root), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
