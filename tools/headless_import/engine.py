"""Core headless Collection update engine for notes, note-types, and tagged deletion."""

from __future__ import annotations

import shutil
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

from sources import (
    capture_note_type_files,
    compute_yaml_removal,
    deck_hierarchy_ancestors,
    deck_matches_hierarchy,
    discover_note_type_names,
    load_note_type_source,
    resolve_entry_selection,
    validate_deck_name,
    validate_note_type_names,
    write_text_atomic,
)
from targets import (
    collection_access,
    copy_database,
    database_state,
    native_database_state,
    prerequisites,
    require_desktop_closed,
    validate_media,
)


DEFAULT_DELETE_TAG = "REPO_DELETE"


def native_field_text(col: Any, value: str) -> str:
    return unicodedata.normalize("NFC", value) if col.conf.get("normalize_note_text", True) else value


def normalize_tag(tag: str) -> str:
    return unicodedata.normalize("NFC", tag)


def validate_model_compatible(model: dict[str, Any], source: dict[str, Any]) -> None:
    if (
        model["name"] != source["name"]
        or model["type"] != 0
        or [field["name"] for field in model["flds"]] != source["fields"]
        or [template["name"] for template in model["tmpls"]] != [t["name"] for t in source["templates"]]
    ):
        raise ValueError(f"Unsupported Note Type schema mismatch: {source['name']}")


def create_model(col: Any, source: dict[str, Any]) -> dict[str, Any]:
    model = col.models.new(source["name"])
    for name in source["fields"]:
        col.models.add_field(model, col.models.new_field(name))
    for template in source["templates"]:
        native = col.models.new_template(template["name"])
        native.update(template)
        col.models.add_template(model, native)
    model["css"] = source["css"]
    return col.models.get(col.models.add_dict(model).id)


def retained_state(col: Any, managed_note_ids: set[int]) -> dict[str, Any]:
    """Read-only evidence for retained identities, scheduling, decks, models, and unrelated Notes."""
    return {
        "identities": col.db.all("select id, guid, mid from notes order by id"),
        "unrelated_notes": [
            row for row in col.db.all("select * from notes order by id") if row[0] not in managed_note_ids
        ],
        "cards": col.db.all(
            "select id, nid, did, ord, type, queue, due, ivl, factor, "
            "reps, lapses, left, odue, odid, flags, data from cards order by id"
        ),
        "revlog": col.db.all("select * from revlog order by id"),
        "decks": sorted(col.decks.all(), key=lambda deck: deck["id"]),
        "models": sorted(col.models.all(), key=lambda model: model["id"]),
    }


def card_placement_evidence(col: Any, model: dict[str, Any], card_ids: list[int] | set[int]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for cid in sorted(card_ids):
        card = col.get_card(cid)
        deck = col.decks.get(card.did, default=False)
        result.append(
            {
                "id": cid,
                "card_type": model["tmpls"][card.ord]["name"],
                "deck": {"id": card.did, "name": deck["name"] if deck else None},
            }
        )
    return result


def plan_decks(col: Any, requested_names: set[str], *, allow_create: bool) -> list[dict[str, Any]]:
    """Plan Deck resolution and optional automatic creation of missing normal Decks."""
    all_decks = col.decks.all()
    by_name: dict[str, list[dict[str, Any]]] = {}
    for deck in all_decks:
        by_name.setdefault(deck["name"], []).append(deck)

    plan: list[dict[str, Any]] = []
    planned_new_names: set[str] = set()
    for name in sorted(requested_names):
        validate_deck_name(name, "YAML deck")
        matches = by_name.get(name, [])
        if len(matches) > 1:
            raise ValueError(f"Ambiguous existing Deck target: {name}")
        if len(matches) == 1:
            deck = matches[0]
            if deck["dyn"]:
                raise ValueError(f"Filtered Deck target is unsupported: {name}")
            plan.append(
                {
                    "name": name,
                    "action": "existing",
                    "id": deck["id"],
                    "will_create": [],
                }
            )
            continue

        if not allow_create:
            raise ValueError(f"Missing existing Deck target: {name}")

        # Validate hierarchy ancestors: none may be filtered or ambiguous.
        ancestors = deck_hierarchy_ancestors(name)
        missing_for_this: list[str] = []
        for ancestor in ancestors:
            anc_matches = by_name.get(ancestor, [])
            if len(anc_matches) > 1:
                raise ValueError(f"Ambiguous parent Deck in hierarchy for {name}: {ancestor}")
            if len(anc_matches) == 1:
                if anc_matches[0]["dyn"]:
                    raise ValueError(f"Cannot create Deck under filtered parent Deck: {ancestor}")
            elif ancestor not in planned_new_names:
                missing_for_this.append(ancestor)
                planned_new_names.add(ancestor)

        plan.append(
            {
                "name": name,
                "action": "create",
                "id": None,
                "will_create": missing_for_this,
            }
        )
    return plan


def execute_decks(col: Any, deck_plan: list[dict[str, Any]], report_decks: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Resolve existing Decks and create any planned missing normal Decks."""
    resolved: dict[str, dict[str, Any]] = {}
    for item in deck_plan:
        entry = dict(item)
        name = item["name"]
        if item["action"] == "create":
            created = col.decks.add_normal_deck_with_name(name)
            entry["id"] = created.id
            report_decks.append(entry)
            resolved[name] = {"requested": name, "resolved": name, "id": created.id, "created": True}
        else:
            report_decks.append(entry)
            resolved[name] = {"requested": name, "resolved": name, "id": item["id"], "created": False}
    return resolved


def verify_decks_preserved(
    before_decks: list[dict[str, Any]],
    after_decks: list[dict[str, Any]],
    allowed_created_names: set[str],
) -> None:
    before_by_id = {d["id"]: d for d in before_decks}
    after_by_id = {d["id"]: d for d in after_decks}
    for did, old_deck in before_by_id.items():
        if after_by_id.get(did) != old_deck:
            raise ValueError(f"Preservation verification failed: existing Deck modified ({old_deck['name']})")
    new_decks = [d for did, d in after_by_id.items() if did not in before_by_id]
    new_names = {d["name"] for d in new_decks}
    if any(d["dyn"] for d in new_decks):
        raise ValueError("Preservation verification failed: unexpected filtered Deck created")
    if new_names != allowed_created_names:
        raise ValueError(
            f"Preservation verification failed: created Decks {sorted(new_names)} != planned {sorted(allowed_created_names)}"
        )


def _normalized_entries_checked(col: Any, source: dict[str, Any]) -> tuple[list[dict[str, Any]], set[str]]:
    """Normalize ALL entries of a Note Type to enforce Note-Type-wide uniqueness,
    returning (normalized_selected_entries, all_normalized_ids).
    """
    seen_all: set[str] = set()
    selected_files = {entry["source_file"] for entry in source["entries"]}
    selected_ids = {entry["id"] for entry in source["entries"]}
    normalized_selected: list[dict[str, Any]] = []

    for entry in source["all_entries"]:
        fields = [native_field_text(col, value) for value in entry["fields"]]
        norm_id = fields[0]
        if norm_id in seen_all:
            raise ValueError(
                f"Duplicate stable ID after native normalization in {source['name']}: {norm_id}"
            )
        seen_all.add(norm_id)
        if entry["source_file"] in selected_files and entry["id"] in selected_ids:
            tags = [normalize_tag(tag) for tag in entry["tags"]]
            normalized_selected.append({**entry, "fields": fields, "tags": tags})
    return normalized_selected, seen_all


def place_new_managed_cards(
    col: Any,
    operation: dict[str, Any],
    item: dict[str, Any],
    *,
    committed: bool = False,
) -> None:
    """Place only newly generated Cards for one managed Note."""
    note, target = operation["note"], operation["target"]
    model = operation["model"]
    new_cards = sorted(set(col.card_ids_of_note(note.id)) - operation["old_cards"])
    if not new_cards:
        return

    if committed:
        item["new_card_ids"] = new_cards
        item["new_cards"] = card_placement_evidence(col, model, new_cards)
    for cid in new_cards:
        card = col.get_card(cid)
        deck = col.decks.get(card.did, default=False)
        if card.odid or not deck or deck["dyn"]:
            raise ValueError(f"Filtered newly generated Card: {item['note_type']}, {item['id']}")
        template = model["tmpls"][card.ord]
        if template.get("did") and template["did"] != target["id"]:
            raise ValueError(f"Conflicting Template Deck override: {item['note_type']}, {item['id']}")
    item["new_cards_deck"] = target
    misplaced = [cid for cid in new_cards if col.get_card(cid).did != target["id"]]
    try:
        if misplaced:
            col.set_deck(misplaced, target["id"])
    finally:
        if committed:
            item["new_cards"] = card_placement_evidence(col, model, new_cards)


def _plan_notes_for_sources(
    col: Any,
    sources: list[dict[str, Any]],
    resolved_decks: dict[str, dict[str, Any]],
    *,
    delete_tag: str = DEFAULT_DELETE_TAG,
) -> list[dict[str, Any]]:
    delete_tag_cf = normalize_tag(delete_tag).casefold()
    plan: list[dict[str, Any]] = []
    for source in sorted(sources, key=lambda s: s["name"]):
        model = col.models.by_name(source["name"])
        if model is None:
            raise ValueError(
                f"Note Type {source['name']!r} does not exist in this Collection. "
                "Run the 'note-types' subcommand first."
            )
        validate_model_compatible(model, source)
        entries, _all_ids = _normalized_entries_checked(col, source)
        wanted = {entry["fields"][0] for entry in entries}
        matches: dict[str, int] = {}
        for nid in col.models.nids(model["id"]):
            note = col.get_note(nid)
            matching_id = native_field_text(col, note.fields[0])
            if matching_id in wanted:
                if matching_id in matches:
                    raise ValueError(f"Ambiguous existing stable ID in {source['name']}: {note.fields[0]}")
                matches[matching_id] = nid

        for entry in sorted(entries, key=lambda e: e["id"]):
            target = resolved_decks[entry["deck"]]
            nid = matches.get(entry["fields"][0])
            old_cards = set(col.card_ids_of_note(nid)) if nid else set()
            if nid:
                note = col.get_note(nid)
                for cid in old_cards:
                    card = col.get_card(cid)
                    deck = col.decks.get(card.did, default=False)
                    if card.odid or not deck or deck["dyn"]:
                        raise ValueError(f"Filtered source Card: {source['name']}, {entry['id']}")
            else:
                # Guard against recreating Notes tagged for deletion after interrupted cleanup.
                if delete_tag_cf in {tag.casefold() for tag in entry["tags"]}:
                    item = {
                        "note_type": source["name"],
                        "id": entry["id"],
                        "source_file": str(entry["source_file"]),
                        "deck": entry["deck"],
                        "action": "skipped_delete_tagged",
                        "fields": {},
                        "tags_added": [],
                        "tags_removed": [],
                    }
                    plan.append(
                        {
                            "item": item,
                            "entry": entry,
                            "note": None,
                            "model": model,
                            "target": target,
                            "old_cards": set(),
                        }
                    )
                    continue
                note = col.new_note(model)

            changes = {
                name: {"before": old, "after": new}
                for name, old, new in zip(source["fields"], note.fields, entry["fields"])
                if old != new
            }
            old_tags = {tag.casefold(): tag for tag in note.tags}
            new_tags = {tag.casefold(): tag for tag in entry["tags"]}
            added = sorted((new_tags[k] for k in new_tags.keys() - old_tags.keys()), key=str.casefold)
            removed = sorted((old_tags[k] for k in old_tags.keys() - new_tags.keys()), key=str.casefold)
            action = "add" if not nid else "update" if (changes or added or removed) else "unchanged"
            item = {
                "note_type": source["name"],
                "id": entry["id"],
                "source_file": str(entry["source_file"]),
                "deck": entry["deck"],
                "action": action,
                "fields": changes,
                "tags_added": added,
                "tags_removed": removed,
            }
            plan.append(
                {
                    "item": item,
                    "entry": entry,
                    "note": note,
                    "model": model,
                    "target": target,
                    "old_cards": old_cards,
                }
            )
    return plan


def _execute_note_operations(
    col: Any,
    plan: list[dict[str, Any]],
    report_notes: list[dict[str, Any]],
    *,
    committed: bool = False,
) -> None:
    for operation in plan:
        item = dict(operation["item"])
        if item["action"] == "skipped_delete_tagged":
            report_notes.append(item)
            continue
        note, entry, target = operation["note"], operation["entry"], operation["target"]
        if item["action"] in {"add", "update"}:
            note.fields = entry["fields"][:]
            note.tags = entry["tags"][:]
            if item["action"] == "update":
                col.update_note(note)
            else:
                col.add_note(note, target["id"])
            report_notes.append(item)
        else:
            report_notes.append(item)
        if committed:
            item["note_id"] = note.id
        place_new_managed_cards(col, operation, item, committed=committed)


def _verify_notes_persistence(
    col: Any,
    plan: list[dict[str, Any]],
    before: dict[str, Any],
    report_notes: list[dict[str, Any]],
    allowed_created_decks: set[str],
) -> None:
    managed = {op["note"].id for op in plan if op["note"] is not None}
    after = retained_state(col, managed)
    for key in ("unrelated_notes", "revlog", "models"):
        if before[key] != after[key]:
            raise ValueError(f"Preservation verification failed: {key}")
    verify_decks_preserved(before["decks"], after["decks"], allowed_created_decks)
    for key in ("identities", "cards"):
        actual = {row[0]: row for row in after[key]}
        if any(actual.get(row[0]) != row for row in before[key]):
            raise ValueError(f"Retained {key} changed")
    for operation, item in zip(plan, report_notes):
        if item["action"] == "skipped_delete_tagged":
            continue
        note = col.get_note(operation["note"].id)
        entry = operation["entry"]
        if (
            note.fields != entry["fields"]
            or {t.casefold() for t in note.tags} != {t.casefold() for t in entry["tags"]}
        ):
            raise ValueError(f"Persisted Fields/tags differ: {item['note_type']}, {entry['id']}")
        for cid in set(col.card_ids_of_note(note.id)) - operation["old_cards"]:
            if col.get_card(cid).did != operation["target"]["id"]:
                raise ValueError(f"New Card placement differs: {item['note_type']}, {entry['id']}")


def _target_summary(target: dict[str, Any], versions: dict[str, str]) -> dict[str, Any]:
    return {
        "kind": target["kind"],
        "name": target["name"],
        "auto_selected": target["auto_selected"],
        "collection": str(target["collection"]),
        "desktop_version": versions["desktop_version"],
        "package_version": versions["package_version"],
    }


def _copy_media_to_temp(collection: Path, temp_dir: Path, media_names: set[str]) -> None:
    if not media_names:
        return
    src_dir = collection.parent / "collection.media"
    dst_dir = temp_dir / "collection.media"
    dst_dir.mkdir(exist_ok=True)
    for name in sorted(media_names):
        shutil.copyfile(src_dir / name, dst_dir / name)


def run_notes(
    *,
    repo_root: Path,
    local_root: Path,
    anki_app: Path,
    sandbox_name: str | None = None,
    profile_name: str | None = None,
    anki_base: Path | None = None,
    files: list[Path] | None = None,
    note_types: list[str] | None = None,
    decks: list[str] | None = None,
    approve: bool = False,
    report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Dry-run (default) or apply (--approve) YAML Note entries with automatic normal Deck creation."""
    out = report if report is not None else {}
    out.update(
        {
            "command": "notes",
            "mode": "apply" if approve else "dry_run",
            "decks": [],
            "notes": [],
            "rehearsal_verified": False,
            "persistence_verified": False,
        }
    )

    with collection_access(
        local_root=local_root,
        anki_app=anki_app,
        sandbox_name=sandbox_name,
        profile_name=profile_name,
        anki_base=anki_base,
    ) as (target, versions):
        collection = target["collection"]
        out["target"] = _target_summary(target, versions)

        nt_names, selected_by_nt = resolve_entry_selection(
            repo_root, files=files, note_types=note_types, decks=decks
        )
        captured, source_digest = capture_note_type_files(repo_root, nt_names)
        sources = [
            load_note_type_source(
                repo_root / "note-types" / name,
                captured=captured,
                selected_entry_files=selected_by_nt[name],
            )
            for name in nt_names
        ]
        selected_media = {m for s in sources for m in s["entry_media"]}
        _media_dir, media_digest = validate_media(collection, selected_media)
        requested_decks = {entry["deck"] for s in sources for entry in s["entries"]}

        from anki.collection import Collection

        # Always rehearse on a disposable WAL-consistent copy first.
        rehearsal_decks: list[dict[str, Any]] = []
        rehearsal_notes: list[dict[str, Any]] = []
        with tempfile.TemporaryDirectory(prefix="anki-rehearsal-") as temp:
            copy = Path(temp) / "collection.anki2"
            copy_database(collection, copy)
            db_digest = database_state(copy)
            _copy_media_to_temp(collection, Path(temp), selected_media)
            col = Collection(str(copy))
            try:
                native_state = native_database_state(col)
                deck_plan = plan_decks(col, requested_decks, allow_create=True)
                pre_resolved = {
                    item["name"]: {"requested": item["name"], "resolved": item["name"], "id": item["id"]}
                    for item in deck_plan
                }
                initial_plan = _plan_notes_for_sources(col, sources, pre_resolved)
                active_decks = {
                    op["entry"]["deck"]
                    for op in initial_plan
                    if op["item"]["action"] != "skipped_delete_tagged"
                }
                # Only create missing Decks for non-skipped entries; still validate all existing Decks.
                deck_plan = [
                    item
                    for item in deck_plan
                    if item["action"] == "existing" or item["name"] in active_decks
                ]
                allowed_created_decks = {d for item in deck_plan for d in item["will_create"]}
                managed_before = {
                    op["note"].id for op in initial_plan if op["note"] is not None and op["item"]["action"] != "add"
                }
                before = retained_state(col, managed_before)
                resolved_decks = execute_decks(col, deck_plan, rehearsal_decks)
                for op in initial_plan:
                    if op["entry"]["deck"] in resolved_decks:
                        op["target"] = resolved_decks[op["entry"]["deck"]]
                _execute_note_operations(col, initial_plan, rehearsal_notes, committed=False)
            finally:
                col.close()

            col = Collection(str(copy))
            try:
                _verify_notes_persistence(col, initial_plan, before, rehearsal_notes, allowed_created_decks)
            finally:
                col.close()

        # Verify source/media/database did not shift during rehearsal.
        _, fresh_source_digest = capture_note_type_files(repo_root, nt_names)
        _, fresh_media_digest = validate_media(collection, selected_media)
        if (
            fresh_source_digest != source_digest
            or fresh_media_digest != media_digest
            or database_state(collection) != db_digest
        ):
            raise ValueError("Inputs or Collection changed during rehearsal; rerun the command")

        out["rehearsal_verified"] = True
        if not approve:
            out["decks"] = rehearsal_decks
            out["notes"] = rehearsal_notes
            return out

        # Apply: re-check Desktop, versions, inputs, and native-lock-held database state.
        require_desktop_closed()
        if prerequisites(anki_app) != versions:
            raise ValueError("Anki versions changed during run; rerun the command")
        col = Collection(str(collection))
        try:
            if native_database_state(col) != native_state:
                raise ValueError("Collection changed at native lock acquisition; rerun the command")
            fresh_captured, fresh_source_digest = capture_note_type_files(repo_root, nt_names)
            if fresh_source_digest != source_digest:
                raise ValueError("Inputs changed at native lock acquisition; rerun the command")
            fresh_sources = [
                load_note_type_source(
                    repo_root / "note-types" / name,
                    captured=fresh_captured,
                    selected_entry_files=selected_by_nt[name],
                )
                for name in nt_names
            ]
            _, fresh_media_digest = validate_media(collection, selected_media)
            if fresh_media_digest != media_digest:
                raise ValueError("Target media changed at native lock acquisition; rerun the command")

            actual_deck_plan = plan_decks(col, requested_decks, allow_create=True)
            pre_resolved = {
                item["name"]: {"requested": item["name"], "resolved": item["name"], "id": item["id"]}
                for item in actual_deck_plan
            }
            actual_plan = _plan_notes_for_sources(col, fresh_sources, pre_resolved)
            active_decks = {
                op["entry"]["deck"]
                for op in actual_plan
                if op["item"]["action"] != "skipped_delete_tagged"
            }
            actual_deck_plan = [
                item
                for item in actual_deck_plan
                if item["action"] == "existing" or item["name"] in active_decks
            ]
            if actual_deck_plan != deck_plan:
                raise ValueError("Deck state changed at native lock acquisition; rerun the command")
            managed_before = {
                op["note"].id for op in actual_plan if op["note"] is not None and op["item"]["action"] != "add"
            }
            before = retained_state(col, managed_before)
            resolved_decks = execute_decks(col, actual_deck_plan, out["decks"])
            for op in actual_plan:
                if op["entry"]["deck"] in resolved_decks:
                    op["target"] = resolved_decks[op["entry"]["deck"]]
            _execute_note_operations(col, actual_plan, out["notes"], committed=True)
        finally:
            col.close()

        col = Collection(str(collection))
        try:
            _verify_notes_persistence(col, actual_plan, before, out["notes"], allowed_created_decks)
            out["persistence_verified"] = True
        finally:
            col.close()
        return out


def _plan_note_types(col: Any, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    plan: list[dict[str, Any]] = []
    for source in sorted(sources, key=lambda s: s["name"]):
        model = col.models.by_name(source["name"])
        if model is not None:
            validate_model_compatible(model, source)
            changes = [
                {
                    "name": template["name"],
                    "front_changed": template["qfmt"] != desired["qfmt"],
                    "back_changed": template["afmt"] != desired["afmt"],
                }
                for template, desired in zip(model["tmpls"], source["templates"])
                if template["qfmt"] != desired["qfmt"] or template["afmt"] != desired["afmt"]
            ]
            css_changed = model["css"] != source["css"]
            action = "update" if (changes or css_changed) else "unchanged"
            nids = set(col.models.nids(model["id"]))
            # Classify existing Notes as managed vs unrelated using all YAML entries of this Note Type.
            all_ids = {native_field_text(col, e["fields"][0]) for e in source["all_entries"]}
            managed_nids = {
                nid for nid in nids if native_field_text(col, col.get_note(nid).fields[0]) in all_ids
            }
            count = len(nids)
            managed_count = len(managed_nids)
            unrelated_count = count - managed_count
        else:
            changes = [
                {"name": template["name"], "front_changed": True, "back_changed": True}
                for template in source["templates"]
            ]
            css_changed = True
            action = "create"
            count = managed_count = unrelated_count = 0
        plan.append(
            {
                "note_type": source["name"],
                "action": action,
                "templates_changed": [c["name"] for c in changes],
                "template_changes": changes,
                "styling_changed": css_changed,
                "existing_notes_affected": count,
                "existing_managed_notes": managed_count,
                "existing_unrelated_notes": unrelated_count,
                "managed_new_cards": 0,
                "unrelated_new_cards": 0,
            }
        )
    return plan


def _execute_note_types(
    col: Any,
    sources: list[dict[str, Any]],
    type_plan: list[dict[str, Any]],
    report_types: list[dict[str, Any]],
    report_generated: list[dict[str, Any]],
    *,
    committed: bool = False,
) -> tuple[dict[int, set[int]], list[dict[str, Any]]]:
    """Create missing Note Types or update retained Templates/CSS; place any newly generated managed Cards."""
    sorted_sources = sorted(sources, key=lambda s: s["name"])
    # Snapshot existing Cards & managed mapping BEFORE any Note Type mutation.
    cards_before: dict[int, set[int]] = {}
    managed_by_nt: dict[str, dict[int, dict[str, Any]]] = {}
    for source in sorted_sources:
        model = col.models.by_name(source["name"])
        if model is None:
            managed_by_nt[source["name"]] = {}
            continue
        entries_by_norm_id: dict[str, dict[str, Any]] = {}
        for entry in source["all_entries"]:
            norm_id = native_field_text(col, entry["fields"][0])
            entries_by_norm_id[norm_id] = entry
        nt_managed: dict[int, dict[str, Any]] = {}
        for nid in col.models.nids(model["id"]):
            cards_before[nid] = set(col.card_ids_of_note(nid))
            note = col.get_note(nid)
            norm_id = native_field_text(col, note.fields[0])
            if norm_id in entries_by_norm_id:
                nt_managed[nid] = entries_by_norm_id[norm_id]
        managed_by_nt[source["name"]] = nt_managed

    placed_ops: list[dict[str, Any]] = []
    try:
        for source, item in zip(sorted_sources, type_plan):
            entry = dict(item)
            if item["action"] == "create":
                create_model(col, source)
            elif item["action"] == "update":
                model = col.models.by_name(source["name"])
                for native, desired in zip(model["tmpls"], source["templates"]):
                    native["qfmt"], native["afmt"] = desired["qfmt"], desired["afmt"]
                model["css"] = source["css"]
                col.models.update_dict(model)
            report_types.append(entry)

            model = col.models.by_name(source["name"])
            nt_managed = managed_by_nt[source["name"]]
            new_managed = 0
            new_unrelated = 0
            for nid in sorted(col.models.nids(model["id"])):
                old_cids = cards_before.get(nid, set())
                new_cids = sorted(set(col.card_ids_of_note(nid)) - old_cids)
                if not new_cids:
                    continue
                if nid in nt_managed:
                    new_managed += len(new_cids)
                    yaml_entry = nt_managed[nid]
                    deck_name = yaml_entry["deck"]
                    matches = [d for d in col.decks.all() if d["name"] == deck_name]
                    if len(matches) != 1 or matches[0]["dyn"]:
                        raise ValueError(
                            f"Newly generated Card for {source['name']} {yaml_entry['id']} requires existing normal Deck {deck_name!r}. "
                            "Run 'notes' to create missing Decks first."
                        )
                    target_deck = {"requested": deck_name, "resolved": deck_name, "id": matches[0]["id"]}
                    op = {
                        "note": col.get_note(nid),
                        "model": model,
                        "target": target_deck,
                        "old_cards": old_cids,
                        "entry": yaml_entry,
                    }
                    gen_item = {
                        "note_type": source["name"],
                        "id": yaml_entry["id"],
                        "note_id": nid,
                    }
                    place_new_managed_cards(col, op, gen_item, committed=committed)
                    report_generated.append(gen_item)
                    placed_ops.append(op)
                else:
                    new_unrelated += len(new_cids)
            entry["managed_new_cards"] = new_managed
            entry["unrelated_new_cards"] = new_unrelated
        return cards_before, placed_ops
    except (Exception, KeyboardInterrupt):
        if committed:
            fallback: list[dict[str, Any]] = []
            for source in sorted_sources:
                model = col.models.by_name(source["name"])
                if not model:
                    continue
                for nid, yaml_entry in sorted(managed_by_nt[source["name"]].items()):
                    new_cids = sorted(set(col.card_ids_of_note(nid)) - cards_before.get(nid, set()))
                    if new_cids:
                        fallback.append(
                            {
                                "note_type": source["name"],
                                "id": yaml_entry["id"],
                                "note_id": nid,
                                "new_cards": card_placement_evidence(col, model, new_cids),
                            }
                        )
            report_generated[:] = fallback
        raise


def _verify_note_types_persistence(
    col: Any,
    sources: list[dict[str, Any]],
    before: dict[str, Any],
    placed_ops: list[dict[str, Any]],
) -> None:
    after = retained_state(col, set())
    for key in ("unrelated_notes", "revlog", "decks"):
        if before[key] != after[key]:
            raise ValueError(f"Preservation verification failed: {key}")
    names = {s["name"] for s in sources}
    if [m for m in before["models"] if m["name"] not in names] != [
        m for m in after["models"] if m["name"] not in names
    ]:
        raise ValueError("Preservation verification failed: unrelated Note Types")
    for source in sources:
        model = col.models.by_name(source["name"])
        if (
            not model
            or model["css"] != source["css"]
            or model["type"] != 0
            or [f["name"] for f in model["flds"]] != source["fields"]
            or [{k: t[k] for k in ("name", "qfmt", "afmt")} for t in model["tmpls"]] != source["templates"]
        ):
            raise ValueError(f"Persisted Note Type differs: {source['name']}")
        old = next((m for m in before["models"] if m["name"] == source["name"]), None)
        if old:
            ignored = {"css", "tmpls", "mod", "usn", "req"}
            if {k: v for k, v in old.items() if k not in ignored} != {
                k: v for k, v in model.items() if k not in ignored
            }:
                raise ValueError(f"Retained Note Type metadata changed: {source['name']}")
            for prev_t, cur_t in zip(old["tmpls"], model["tmpls"]):
                if {k: v for k, v in prev_t.items() if k not in {"qfmt", "afmt"}} != {
                    k: v for k, v in cur_t.items() if k not in {"qfmt", "afmt"}
                }:
                    raise ValueError(f"Retained Card Type metadata changed: {source['name']}")
    for key in ("identities", "cards"):
        actual = {row[0]: row for row in after[key]}
        if any(actual.get(row[0]) != row for row in before[key]):
            raise ValueError(f"Retained {key} changed")
    for op in placed_ops:
        for cid in set(col.card_ids_of_note(op["note"].id)) - op["old_cards"]:
            if col.get_card(cid).did != op["target"]["id"]:
                raise ValueError(f"New Card placement differs: {op['model']['name']}, {op['entry']['id']}")


def run_note_types(
    *,
    repo_root: Path,
    local_root: Path,
    anki_app: Path,
    sandbox_name: str | None = None,
    profile_name: str | None = None,
    anki_base: Path | None = None,
    note_types: list[str],
    approve: bool = False,
    report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Dry-run (default) or apply (--approve) Note Type creation, retained Templates, and shared CSS."""
    if not note_types:
        raise ValueError("Select at least one --note-type")
    out = report if report is not None else {}
    out.update(
        {
            "command": "note-types",
            "mode": "apply" if approve else "dry_run",
            "note_types": [],
            "generated_cards": [],
            "rehearsal_verified": False,
            "persistence_verified": False,
        }
    )

    with collection_access(
        local_root=local_root,
        anki_app=anki_app,
        sandbox_name=sandbox_name,
        profile_name=profile_name,
        anki_base=anki_base,
    ) as (target, versions):
        collection = target["collection"]
        out["target"] = _target_summary(target, versions)
        nt_names = validate_note_type_names(note_types)
        captured, source_digest = capture_note_type_files(repo_root, nt_names)
        sources = [load_note_type_source(repo_root / "note-types" / name, captured=captured) for name in nt_names]
        template_media = {m for s in sources for m in s["template_media"]}
        _media_dir, media_digest = validate_media(collection, template_media)

        from anki.collection import Collection

        rehearsal_types: list[dict[str, Any]] = []
        rehearsal_generated: list[dict[str, Any]] = []
        with tempfile.TemporaryDirectory(prefix="anki-rehearsal-") as temp:
            copy = Path(temp) / "collection.anki2"
            copy_database(collection, copy)
            db_digest = database_state(copy)
            _copy_media_to_temp(collection, Path(temp), template_media)
            col = Collection(str(copy))
            try:
                native_state = native_database_state(col)
                type_plan = _plan_note_types(col, sources)
                before = retained_state(col, set())
                _cards_before, placed_ops = _execute_note_types(
                    col, sources, type_plan, rehearsal_types, rehearsal_generated, committed=False
                )
            finally:
                col.close()

            col = Collection(str(copy))
            try:
                _verify_note_types_persistence(col, sources, before, placed_ops)
            finally:
                col.close()

        _, fresh_source_digest = capture_note_type_files(repo_root, nt_names)
        _, fresh_media_digest = validate_media(collection, template_media)
        if (
            fresh_source_digest != source_digest
            or fresh_media_digest != media_digest
            or database_state(collection) != db_digest
        ):
            raise ValueError("Inputs or Collection changed during rehearsal; rerun the command")

        out["rehearsal_verified"] = True
        if not approve:
            out["note_types"] = rehearsal_types
            out["generated_cards"] = rehearsal_generated
            return out

        require_desktop_closed()
        if prerequisites(anki_app) != versions:
            raise ValueError("Anki versions changed during run; rerun the command")
        col = Collection(str(collection))
        try:
            if native_database_state(col) != native_state:
                raise ValueError("Collection changed at native lock acquisition; rerun the command")
            fresh_captured, fresh_source_digest = capture_note_type_files(repo_root, nt_names)
            if fresh_source_digest != source_digest:
                raise ValueError("Inputs changed at native lock acquisition; rerun the command")
            fresh_sources = [
                load_note_type_source(repo_root / "note-types" / name, captured=fresh_captured) for name in nt_names
            ]
            _, fresh_media_digest = validate_media(collection, template_media)
            if fresh_media_digest != media_digest:
                raise ValueError("Target media changed at native lock acquisition; rerun the command")

            actual_type_plan = _plan_note_types(col, fresh_sources)
            if actual_type_plan != type_plan:
                raise ValueError("Note Type state changed at native lock acquisition; rerun the command")
            before = retained_state(col, set())
            _cards_before, placed_ops = _execute_note_types(
                col, fresh_sources, actual_type_plan, out["note_types"], out["generated_cards"], committed=True
            )
        finally:
            col.close()

        col = Collection(str(collection))
        try:
            _verify_note_types_persistence(col, fresh_sources, before, placed_ops)
            out["persistence_verified"] = True
        finally:
            col.close()
        return out


def _plan_delete(
    col: Any,
    all_sources: list[dict[str, Any]],
    *,
    tag: str,
    selected_files: set[Path] | None,
    selected_note_types: set[str] | None,
    selected_decks: set[str] | None,
    allow_cross_deck_cards: bool,
) -> dict[str, Any]:
    tag_cf = normalize_tag(tag).casefold()

    # Build authoritative repo index across all Note Types (detecting native-normalized collisions).
    repo_by_nt_id: dict[tuple[str, str], dict[str, Any]] = {}
    id_field_by_nt: dict[str, str] = {}
    in_scope_entries: list[dict[str, Any]] = []

    for source in sorted(all_sources, key=lambda s: s["name"]):
        id_field_by_nt[source["name"]] = source["id_field"]
        seen_norm: set[str] = set()
        for entry in source["all_entries"]:
            norm_id = native_field_text(col, entry["fields"][0])
            if norm_id in seen_norm:
                raise ValueError(
                    f"Duplicate stable ID after native normalization in {source['name']}: {norm_id}"
                )
            seen_norm.add(norm_id)
            norm_entry = {
                **entry,
                "note_type": source["name"],
                "norm_id": norm_id,
                "tags": [normalize_tag(t) for t in entry["tags"]],
            }
            repo_by_nt_id[(source["name"], norm_id)] = norm_entry

            if selected_files is not None and entry["source_file"] not in selected_files:
                continue
            if selected_note_types is not None and source["name"] not in selected_note_types:
                continue
            in_scope_entries.append(norm_entry)

    # Index Collection Notes by (note_type_name, norm_first_field) for all models present.
    models_by_id = {m["id"]: m for m in col.models.all()}
    decks_by_id = {d["id"]: d for d in col.decks.all()}
    col_notes_by_key: dict[tuple[str, str], list[int]] = {}
    tagged_collection_nids: list[int] = []

    for nid in col.db.list("select id from notes order by id"):
        note = col.get_note(nid)
        model = models_by_id.get(note.mid)
        if not model:
            continue
        norm_id = native_field_text(col, note.fields[0]) if note.fields else ""
        key = (model["name"], norm_id)
        col_notes_by_key.setdefault(key, []).append(nid)
        if any(normalize_tag(t).casefold() == tag_cf for t in note.tags):
            tagged_collection_nids.append(nid)

    # Check ambiguity for any in-scope repo entry.
    for entry in in_scope_entries:
        key = (entry["note_type"], entry["norm_id"])
        if len(col_notes_by_key.get(key, [])) > 1:
            raise ValueError(
                f"Ambiguous Collection Notes for {entry['note_type']} {entry['id']}: "
                f"multiple Notes match stable ID"
            )

    collection_candidates: list[dict[str, Any]] = []
    skipped_unmatched: list[dict[str, Any]] = []
    matched_repo_keys: set[tuple[str, str]] = set()

    for nid in tagged_collection_nids:
        note = col.get_note(nid)
        model = models_by_id[note.mid]
        nt_name = model["name"]
        norm_id = native_field_text(col, note.fields[0]) if note.fields else ""
        key = (nt_name, norm_id)

        card_ids = sorted(col.card_ids_of_note(nid))
        cards_info: list[dict[str, Any]] = []
        card_decks: list[str] = []
        has_filtered = False
        for cid in card_ids:
            card = col.get_card(cid)
            deck = decks_by_id.get(card.did)
            deck_name = deck["name"] if deck else ""
            if card.odid or not deck or deck["dyn"]:
                has_filtered = True
            card_decks.append(deck_name)
            cards_info.append(
                {
                    "id": cid,
                    "card_type": model["tmpls"][card.ord]["name"] if card.ord < len(model["tmpls"]) else str(card.ord),
                    "deck": {"id": card.did, "name": deck_name},
                }
            )

        repo_entry = repo_by_nt_id.get(key)
        if repo_entry is None:
            # Unmatched Collection Note carrying the tag: report if in selected Deck / Note Type scope.
            in_nt = selected_note_types is None or nt_name in selected_note_types
            in_deck = selected_decks is None or any(deck_matches_hierarchy(d, selected_decks) for d in card_decks)
            if selected_files is None and in_nt and in_deck:
                skipped_unmatched.append(
                    {
                        "note_id": nid,
                        "note_type": nt_name,
                        "first_field": note.fields[0] if note.fields else "",
                        "decks": sorted(set(card_decks)),
                        "card_count": len(card_ids),
                    }
                )
            continue

        # Check explicit --file / --note-type scope.
        if selected_files is not None and repo_entry["source_file"] not in selected_files:
            continue
        if selected_note_types is not None and nt_name not in selected_note_types:
            continue

        # Check --deck scope.
        if selected_decks is not None:
            in_card_deck = any(deck_matches_hierarchy(d, selected_decks) for d in card_decks)
            in_yaml_deck = deck_matches_hierarchy(repo_entry["deck"], selected_decks)
            if not (in_card_deck or in_yaml_deck):
                continue

        if has_filtered:
            raise ValueError(
                f"Cannot delete Note {nt_name} {repo_entry['id']} (note_id={nid}): has a Card in a filtered Deck"
            )

        outside_cards = []
        if selected_decks is not None:
            outside_cards = [
                c for c in cards_info if not deck_matches_hierarchy(c["deck"]["name"], selected_decks)
            ]
            if outside_cards and not allow_cross_deck_cards:
                outside_desc = ", ".join(
                    f"{c['card_type']} in '{c['deck']['name']}'" for c in outside_cards
                )
                raise ValueError(
                    f"Note {nt_name} {repo_entry['id']} (note_id={nid}) has Cards outside selected Deck(s): "
                    f"{outside_desc}. Deleting a Note deletes all its Cards; widen --deck or pass --allow-cross-deck-cards."
                )

        matched_repo_keys.add(key)
        collection_candidates.append(
            {
                "note_id": nid,
                "note_type": nt_name,
                "id": repo_entry["id"],
                "source_file": str(repo_entry["source_file"]),
                "yaml_deck": repo_entry["deck"],
                "cards": cards_info,
                "outside_selected_deck_cards": outside_cards,
                "status": "delete_in_collection_and_yaml",
            }
        )

    # Identify YAML entries already absent from the Collection (e.g. interrupted cleanup or manual deletion).
    already_deleted_candidates: list[dict[str, Any]] = []
    for entry in sorted(in_scope_entries, key=lambda e: (e["note_type"], e["id"])):
        key = (entry["note_type"], entry["norm_id"])
        if key in matched_repo_keys:
            continue
        if tag_cf not in {t.casefold() for t in entry["tags"]}:
            continue
        if selected_decks is not None and not deck_matches_hierarchy(entry["deck"], selected_decks):
            continue
        if col_notes_by_key.get(key):
            # Exists in Collection WITHOUT the deletion tag yet: do NOT delete or remove YAML!
            continue
        already_deleted_candidates.append(
            {
                "note_id": None,
                "note_type": entry["note_type"],
                "id": entry["id"],
                "source_file": str(entry["source_file"]),
                "yaml_deck": entry["deck"],
                "cards": [],
                "outside_selected_deck_cards": [],
                "status": "already_deleted_in_collection",
            }
        )

    collection_candidates.sort(key=lambda c: (c["note_type"], c["id"]))
    return {
        "collection_candidates": collection_candidates,
        "already_deleted_candidates": already_deleted_candidates,
        "skipped_unmatched_collection_notes": skipped_unmatched,
        "id_field_by_nt": id_field_by_nt,
    }


def _verify_delete_persistence(
    col: Any,
    deleted_candidates: list[dict[str, Any]],
    already_deleted_candidates: list[dict[str, Any]],
    before: dict[str, Any],
) -> None:
    deleted_nids = {c["note_id"] for c in deleted_candidates}
    deleted_cids = {card["id"] for c in deleted_candidates for card in c["cards"]}

    remaining_nids = set(col.db.list("select id from notes"))
    remaining_cids = set(col.db.list("select id from cards"))
    if remaining_nids & deleted_nids:
        raise ValueError(f"Deleted Notes still exist after reopen: {sorted(remaining_nids & deleted_nids)}")
    if remaining_cids & deleted_cids:
        raise ValueError(f"Deleted Cards still exist after reopen: {sorted(remaining_cids & deleted_cids)}")

    # Verify already-deleted YAML cleanup candidates are genuinely absent from Collection.
    for cand in already_deleted_candidates:
        model = col.models.by_name(cand["note_type"])
        if model is None:
            continue
        target_norm = native_field_text(col, cand["id"])
        for nid in col.models.nids(model["id"]):
            if native_field_text(col, col.get_note(nid).fields[0]) == target_norm:
                raise ValueError(
                    f"Expected {cand['note_type']} {cand['id']} to be absent from Collection before YAML removal"
                )

    after = retained_state(col, deleted_nids)
    for key in ("unrelated_notes", "revlog", "decks", "models"):
        if before[key] != after[key]:
            raise ValueError(f"Preservation verification failed after deletion: {key}")

    # Every non-deleted Card and Note identity must remain unchanged.
    after_ids = {row[0]: row for row in after["identities"]}
    for row in before["identities"]:
        if row[0] not in deleted_nids and after_ids.get(row[0]) != row:
            raise ValueError("Preservation verification failed: retained Note identity changed")
    after_cards = {row[0]: row for row in after["cards"]}
    for row in before["cards"]:
        if row[0] not in deleted_cids and after_cards.get(row[0]) != row:
            raise ValueError("Preservation verification failed: retained Card changed")


def run_delete(
    *,
    repo_root: Path,
    local_root: Path,
    anki_app: Path,
    sandbox_name: str | None = None,
    profile_name: str | None = None,
    anki_base: Path | None = None,
    tag: str = DEFAULT_DELETE_TAG,
    files: list[Path] | None = None,
    note_types: list[str] | None = None,
    decks: list[str] | None = None,
    allow_cross_deck_cards: bool = False,
    approve: bool = False,
    report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Dry-run (default) or apply (--approve) Collection-first tagged Note deletion then YAML cleanup."""
    if not files and not note_types and not decks:
        raise ValueError("Select at least one --deck, --file, or --note-type for deletion")
    if not tag or not tag.strip() or any(ch.isspace() for ch in tag):
        raise ValueError(f"Invalid deletion tag: {tag!r}")

    out = report if report is not None else {}
    out.update(
        {
            "command": "delete",
            "mode": "apply" if approve else "dry_run",
            "tag": normalize_tag(tag),
            "collection_deletion": {
                "candidates": [],
                "deleted_note_ids": [],
                "deleted_card_ids": [],
                "verified": False,
            },
            "yaml_cleanup": {
                "planned_files": [],
                "files_updated": [],
                "files_pending": [],
                "entries_removed": [],
                "already_deleted_in_collection": [],
            },
            "skipped_unmatched_collection_notes": [],
            "rehearsal_verified": False,
            "persistence_verified": False,
        }
    )

    with collection_access(
        local_root=local_root,
        anki_app=anki_app,
        sandbox_name=sandbox_name,
        profile_name=profile_name,
        anki_base=anki_base,
    ) as (target, versions):
        collection = target["collection"]
        out["target"] = _target_summary(target, versions)

        # Resolve optional narrow selectors cleanly.
        selected_files: set[Path] | None = None
        selected_note_types: set[str] | None = None
        selected_decks: set[str] | None = None

        if files:
            _, by_nt = resolve_entry_selection(repo_root, files=files)
            selected_files = {p for paths in by_nt.values() for p in paths}
        if note_types:
            selected_note_types = set(validate_note_type_names(note_types))
            for nt_name in selected_note_types:
                if not (repo_root / "note-types" / nt_name).is_dir():
                    raise ValueError(f"Unknown Note Type: {nt_name}")
        if decks:
            selected_decks = {validate_deck_name(d, "--deck") for d in decks}

        all_nt_names = discover_note_type_names(repo_root)
        captured, source_digest = capture_note_type_files(repo_root, all_nt_names)
        all_sources = [
            load_note_type_source(repo_root / "note-types" / name, captured=captured)
            for name in all_nt_names
        ]

        from anki.collection import Collection

        # Rehearse Collection deletion and verify YAML removal in memory before any target write.
        with tempfile.TemporaryDirectory(prefix="anki-rehearsal-") as temp:
            copy = Path(temp) / "collection.anki2"
            copy_database(collection, copy)
            db_digest = database_state(copy)
            col = Collection(str(copy))
            try:
                native_state = native_database_state(col)
                plan = _plan_delete(
                    col,
                    all_sources,
                    tag=tag,
                    selected_files=selected_files,
                    selected_note_types=selected_note_types,
                    selected_decks=selected_decks,
                    allow_cross_deck_cards=allow_cross_deck_cards,
                )
                del_cands = plan["collection_candidates"]
                already_cands = plan["already_deleted_candidates"]
                del_nids = [c["note_id"] for c in del_cands]
                before = retained_state(col, set(del_nids))
                if del_nids:
                    col.remove_notes(del_nids)
            finally:
                col.close()

            col = Collection(str(copy))
            try:
                _verify_delete_persistence(col, del_cands, already_cands, before)
            finally:
                col.close()

        # Pre-compute and validate YAML edits in memory from the captured bytes.
        removals_by_file: dict[Path, tuple[str, set[str]]] = {}
        for cand in del_cands + already_cands:
            src_path = Path(cand["source_file"]).resolve()
            id_field = plan["id_field_by_nt"][cand["note_type"]]
            removals_by_file.setdefault(src_path, (id_field, set()))[1].add(cand["id"])

        planned_yaml_edits: dict[Path, tuple[str, list[str]]] = {}
        for src_path in sorted(removals_by_file):
            id_field, ids = removals_by_file[src_path]
            raw_text = captured[src_path].decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            updated_text, removed_ids = compute_yaml_removal(raw_text, id_field, ids)
            if set(removed_ids) != ids:
                raise ValueError(
                    f"YAML cleanup mismatch for {src_path.name}: expected {sorted(ids)}, found {sorted(removed_ids)}"
                )
            planned_yaml_edits[src_path] = (updated_text, removed_ids)

        # Verify source/database stability during rehearsal.
        _, fresh_source_digest = capture_note_type_files(repo_root, all_nt_names)
        if fresh_source_digest != source_digest or database_state(collection) != db_digest:
            raise ValueError("Inputs or Collection changed during rehearsal; rerun the command")

        out["rehearsal_verified"] = True
        out["collection_deletion"]["candidates"] = del_cands
        out["skipped_unmatched_collection_notes"] = plan["skipped_unmatched_collection_notes"]
        out["yaml_cleanup"]["already_deleted_in_collection"] = already_cands
        out["yaml_cleanup"]["planned_files"] = [
            {"file": str(p), "ids": ids} for p, (_, ids) in sorted(planned_yaml_edits.items())
        ]
        out["yaml_cleanup"]["files_pending"] = [str(p) for p in sorted(planned_yaml_edits)]

        if not approve:
            return out

        # Apply Phase 1: Collection deletion under native lock with TOCTOU verification.
        require_desktop_closed()
        if prerequisites(anki_app) != versions:
            raise ValueError("Anki versions changed during run; rerun the command")

        col = Collection(str(collection))
        try:
            if native_database_state(col) != native_state:
                raise ValueError("Collection changed at native lock acquisition; rerun the command")
            _, fresh_source_digest = capture_note_type_files(repo_root, all_nt_names)
            if fresh_source_digest != source_digest:
                raise ValueError("Inputs changed at native lock acquisition; rerun the command")

            del_nids = [c["note_id"] for c in del_cands]
            before = retained_state(col, set(del_nids))
            if del_nids:
                col.remove_notes(del_nids)
                out["collection_deletion"]["deleted_note_ids"] = del_nids
                out["collection_deletion"]["deleted_card_ids"] = [
                    card["id"] for c in del_cands for card in c["cards"]
                ]
        finally:
            col.close()

        # Apply Phase 2: Independently reopen and verify Collection deletion BEFORE touching any YAML!
        col = Collection(str(collection))
        try:
            _verify_delete_persistence(col, del_cands, already_cands, before)
            out["collection_deletion"]["verified"] = True
        finally:
            col.close()

        # Apply Phase 3: Verified YAML entry cleanup.
        for src_path in sorted(planned_yaml_edits):
            updated_text, removed_ids = planned_yaml_edits[src_path]
            write_text_atomic(src_path, updated_text)
            out["yaml_cleanup"]["files_updated"].append({"file": str(src_path), "ids": removed_ids})
            out["yaml_cleanup"]["entries_removed"].extend(
                {"file": str(src_path), "id": entry_id} for entry_id in removed_ids
            )
            out["yaml_cleanup"]["files_pending"].remove(str(src_path))

        out["persistence_verified"] = True
        return out
