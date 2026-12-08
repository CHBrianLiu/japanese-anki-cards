#!/usr/bin/env python3
"""
Extract the JLPT N4 + N3 grammar syllabus metadata (only level, chapter, order,
label, slug) from japanesejlpt.com path HTML files, cross-check against
sitemap.xml, and assign permanent GrammarID values in .scratch/jlpt-grammar/syllabus.yaml.

Per D1 (originality policy), this script deliberately discards subtitles and
never fetches or reads individual grammar point page bodies.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

import yaml


def extract_chapters_from_path_html(html_path: Path, expected_level: str) -> list[dict]:
    """Extract the chapters JSON array from a Next.js RSC path page."""
    text = html_path.read_text(encoding="utf-8")
    # Unescape the Next.js self.__next_f.push string chunk containing `"level":"n4","chapters":[`
    needle = f'\\"level\\":\\"{expected_level}\\",\\"chapters\\":['
    start = text.find(needle)
    if start == -1:
        # Also support unescaped JSON if present
        needle_plain = f'"level":"{expected_level}","chapters":['
        start = text.find(needle_plain)
        if start == -1:
            raise ValueError(f"Could not find chapters payload for {expected_level} in {html_path}")
        raw_slice = text[start:]
        escaped = False
    else:
        # Find enclosing JS string literal boundaries or unescape incrementally
        raw_slice = text[start:]
        escaped = True

    if escaped:
        # Decode escaped quotes/backslashes until the matching closing bracket of chapters array.
        # Move to start of '[' after "chapters":
        arr_start = raw_slice.find("[")
        buf: list[str] = []
        depth = 0
        in_str = False
        i = arr_start
        while i < len(raw_slice):
            ch = raw_slice[i]
            if ch == "\\" and i + 1 < len(raw_slice):
                nxt = raw_slice[i + 1]
                if nxt == '"':
                    buf.append('"')
                    in_str = not in_str
                    i += 2
                    continue
                elif nxt == "\\":
                    buf.append("\\")
                    i += 2
                    continue
                elif nxt == "u" and i + 5 < len(raw_slice):
                    buf.append(raw_slice[i : i + 6])
                    i += 6
                    continue
                else:
                    buf.append(ch)
                    i += 1
                    continue
            if not in_str:
                if ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    buf.append(ch)
                    if depth == 0:
                        break
                    i += 1
                    continue
            buf.append(ch)
            i += 1
        chapters_json = "".join(buf)
    else:
        arr_start = raw_slice.find("[")
        depth = 0
        in_str = False
        end = arr_start
        i = arr_start
        while i < len(raw_slice):
            ch = raw_slice[i]
            if ch == "\\" and in_str:
                i += 2
                continue
            if ch == '"':
                in_str = not in_str
            elif not in_str:
                if ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            i += 1
        chapters_json = raw_slice[arr_start:end]

    chapters = json.loads(chapters_json)
    if not isinstance(chapters, list) or not chapters:
        raise ValueError(f"Parsed empty chapters list for {expected_level}")
    return chapters


def extract_sitemap_slugs(sitemap_path: Path, level: str) -> list[str]:
    """Return all grammar slugs for the given level ('n4' or 'n3') in sitemap.xml order."""
    tree = ET.parse(sitemap_path)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    prefix = f"/learn-japanese/{level}-grammar/"
    slugs: list[str] = []
    for el in tree.findall(".//sm:loc", ns):
        url = (el.text or "").strip()
        path = urlparse(url).path
        if not path.startswith(prefix):
            continue
        rest = path[len(prefix) :].strip("/")
        if not rest or rest.startswith("page/"):
            continue
        slugs.append(rest)
    return slugs


def build_syllabus(n4_html: Path, n3_html: Path, sitemap_xml: Path) -> dict:
    entries: list[dict] = []
    seen_ids: set[str] = set()
    seen_refs: set[str] = set()

    configs = [
        ("n4", "N4", n4_html, 0, "Japanese::JLPT::N4::Grammar", 20, 146),
        ("n3", "N3", n3_html, 100, "Japanese::JLPT::N3::Grammar", 25, 168),
    ]

    summary: dict[str, dict] = {}

    for lvl_lower, lvl_upper, html_path, file_offset, deck, expected_chapters, expected_count in configs:
        chapters = extract_chapters_from_path_html(html_path, lvl_lower)
        sitemap_slugs = extract_sitemap_slugs(sitemap_xml, lvl_lower)

        if len(chapters) != expected_chapters:
            raise ValueError(
                f"{lvl_upper}: expected {expected_chapters} chapters, got {len(chapters)}"
            )

        prev_chapter = 0
        prev_order = 0
        path_slugs: list[str] = []

        for ch in chapters:
            ch_num = int(ch["num"])
            if ch_num != prev_chapter + 1:
                raise ValueError(f"{lvl_upper}: non-monotonic chapter {ch_num} after {prev_chapter}")
            prev_chapter = ch_num

            file_index = f"{file_offset + ch_num:03d}"
            file_name = f"{file_index}_{lvl_lower}_ch{ch_num:02d}.yaml"
            topics = ch["topics"]
            if not topics:
                raise ValueError(f"{lvl_upper} ch {ch_num}: empty topics list")

            for seq_idx, topic in enumerate(topics, start=1):
                order = int(topic["order"])
                if order <= prev_order:
                    raise ValueError(
                        f"{lvl_upper} ch {ch_num}: non-monotonic order {order} after {prev_order}"
                    )
                prev_order = order

                slug = str(topic["slug"]).strip()
                label = str(topic["title"]).strip()
                if not slug or not label:
                    raise ValueError(f"{lvl_upper} ch {ch_num} #{seq_idx}: missing slug or title")

                grammar_id = f"{file_index}_{seq_idx:04d}"
                syllabus_ref = f"{lvl_lower}/{slug}"

                if grammar_id in seen_ids:
                    raise ValueError(f"Duplicate grammar_id: {grammar_id}")
                if syllabus_ref in seen_refs:
                    raise ValueError(f"Duplicate syllabus_ref: {syllabus_ref}")
                seen_ids.add(grammar_id)
                seen_refs.add(syllabus_ref)
                path_slugs.append(slug)

                # Deliberately store ONLY syllabus metadata (never subtitles or page bodies)
                entries.append(
                    {
                        "grammar_id": grammar_id,
                        "level": lvl_upper,
                        "chapter": ch_num,
                        "order": order,
                        "label": label,
                        "slug": syllabus_ref,
                        "file": file_name,
                        "deck": deck,
                    }
                )

        if len(path_slugs) != expected_count:
            raise ValueError(
                f"{lvl_upper}: expected {expected_count} entries, got {len(path_slugs)}"
            )
        if set(path_slugs) != set(sitemap_slugs):
            only_path = sorted(set(path_slugs) - set(sitemap_slugs))
            only_sitemap = sorted(set(sitemap_slugs) - set(path_slugs))
            raise ValueError(
                f"{lvl_upper}: slug mismatch between path page and sitemap! "
                f"only_path={only_path}, only_sitemap={only_sitemap}"
            )
        if path_slugs != sitemap_slugs:
            # Report ordering difference if any, while keeping path order authoritative
            print(
                f"Note ({lvl_upper}): path order differs slightly from sitemap order; using path order.",
                file=sys.stderr,
            )

        summary[lvl_upper] = {
            "chapters": len(chapters),
            "count": len(path_slugs),
        }

    return {
        "source": "japanesejlpt.com (syllabus metadata only: level, chapter, order, label, slug)",
        "total": len(entries),
        "summary": summary,
        "entries": entries,
    }


class QuotedIdDumper(yaml.SafeDumper):
    pass


def _represent_str(dumper: yaml.SafeDumper, data: str) -> yaml.ScalarNode:
    # Always double-quote grammar_id-like strings (e.g. "001_0001")
    if re.fullmatch(r"\d{3}_\d{4}", data):
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style='"')
    return dumper.represent_scalar("tag:yaml.org,2002:str", data)


QuotedIdDumper.add_representer(str, _represent_str)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract JLPT N4 + N3 syllabus to YAML.")
    parser.add_argument("--n4-html", type=Path, required=True)
    parser.add_argument("--n3-html", type=Path, required=True)
    parser.add_argument("--sitemap-xml", type=Path, required=True)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".scratch/jlpt-grammar/syllabus.yaml"),
    )
    args = parser.parse_args()

    syllabus = build_syllabus(args.n4_html, args.n3_html, args.sitemap_xml)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        yaml.dump(
            syllabus,
            f,
            Dumper=QuotedIdDumper,
            allow_unicode=True,
            sort_keys=False,
            width=120,
        )

    print(
        f"Wrote {syllabus['total']} entries "
        f"(N4: {syllabus['summary']['N4']['count']} in {syllabus['summary']['N4']['chapters']} ch, "
        f"N3: {syllabus['summary']['N3']['count']} in {syllabus['summary']['N3']['chapters']} ch) "
        f"-> {args.output}"
    )


if __name__ == "__main__":
    main()
