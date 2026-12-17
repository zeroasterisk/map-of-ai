#!/usr/bin/env python3
"""Refresh, discovery, and verification CLI for Map of AI — The 2036 Textbook Atlas.

Designed to make monthly catalog refreshes (new frontier models, agent standards,
court rulings, or historical revisions) repeatable and safe without manual coordinate math.

Usage:
  # 1. Inspect current epoch, catalog counts, OKF bundle, and latest Eastern Frontier entries:
  python3 scripts/refresh.py --status

  # 2. Check optional discovery signal from zeroasterisk/aaif-wiki (untrusted candidates only):
  python3 scripts/refresh.py --check-aaif [--aaif-path ../aaif-wiki]

  # 3. Append a new milestone in-place (preserving comments and compact single-line flow YAML):
  python3 scripts/refresh.py --add \\
    --country closed-frontier-labs \\
    --id example-model-2027 \\
    --name "Example Model 2027" \\
    --year 2027.1 \\
    --lod 3 \\
    --one-line "Example frontier release summary in fifteen words or fewer" \\
    --source-url "https://example.org/model-2027" \\
    --source-title "Example Lab, Example Model 2027, Feb 2027"

  # 4. Advance the single-source-of-truth epoch (data/epoch.json):
  python3 scripts/refresh.py --set-epoch 2027.08 --as-of 2027-01-31 --label "January 2027"

  # 5. Rebuild entities, OKF wiki, tiles, anchors, and run all verification gates:
  python3 scripts/refresh.py --build [--rebuild-dem] [--skip-tiles] [--skip-ux]

  # 6. Check external citation URLs concurrently (respecting scripts/link_allowlist.txt):
  python3 scripts/refresh.py --check-links [--since 2026.0 | --all]

  # 7. Scan repository for accidental internal/secret patterns before pushing:
  python3 scripts/refresh.py --audit-leaks [--extra-patterns-file /path/to/local-blocklist.txt]

  # 8. Probe live deployed GitHub Pages endpoints against local catalog counts:
  python3 scripts/refresh.py --verify-live [--base-url https://mapofai.dev]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as _dt
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from epoch import decimal_year as _decimal_year
from epoch import load_epoch as _load_epoch_from_path
from epoch import validate_epoch as _validate_epoch

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SITE_DIR = ROOT / "site"
WIKI_DIR = ROOT / "wiki"
EPOCH_PATH = DATA_DIR / "epoch.json"
ALLOWLIST_PATH = ROOT / "scripts" / "link_allowlist.txt"
AI_CATALOG_PATH = SITE_DIR / ".well-known" / "ai-catalog.json"

AAIF_RAW_INDEX = "https://raw.githubusercontent.com/zeroasterisk/aaif-wiki/main/wiki/index.md"
USER_AGENT = "Mozilla/5.0 (map-of-ai refresh CLI)"

# Generic public-repo hygiene patterns only (pass private/employer/embargoed terms via --extra-patterns-file).
DEFAULT_LEAK_PATTERNS = [
    r"\.corp\.[a-z]+",
    r"@[a-z0-9.-]+\.internal\b",
    r"C:\\Users\\[A-Za-z0-9._-]+\\",
    r"\bghp_[A-Za-z0-9]{20,}\b",
    r"\bgithub_pat_[A-Za-z0-9_]{20,}\b",
    r"\bAIza[0-9A-Za-z_-]{35}\b",
    r"BEGIN [A-Z ]*PRIVATE KEY",
    r"\.a\.run\.app\b",
    r"DO NOT PUBLISH",
]
# Local workstation home-path patterns (checked after masking http(s):// URLs so URL paths like /~user/home/text/
# do not false-positive, while backticks, file:/// URIs, HTML tags, commas, braces, and line starts all match).
# /Users/ is case-sensitive so REST API paths like /users/alice/repos do not false-positive.
LOCAL_HOME_PATTERNS = [
    (r"(?<![A-Za-z0-9._~%-])/(?:var/|export/|usr/local/[a-z0-9._-]+/|mnt/[A-Za-z0-9._-]+/)?home/[A-Za-z0-9._-]+/", re.I | re.M),
    (r"(?<![A-Za-z0-9._~%-])/Users/[A-Za-z0-9._-]+/", re.M),
]
_HTTP_URL_RE = re.compile(r"https?://[^\s\"'<>`)\]]+", re.I)
SCAN_SKIP_DIRS = {".git", "__pycache__", ".cache"}
SCAN_SKIP_PREFIXES = ("site/tiles/", "site/assets/screenshots/", "site/assets/textures/")


def load_epoch() -> dict:
    return _load_epoch_from_path(EPOCH_PATH)


def load_catalog_summary():
    entities_path = SITE_DIR / "entities.json"
    if not entities_path.exists():
        subprocess.run([sys.executable, str(SITE_DIR / "build_entities_json.py"), str(DATA_DIR), str(entities_path)], check=True)
    data = json.loads(entities_path.read_text(encoding="utf-8"))
    continents = data.get("continents", [])
    countries = data.get("countries", [])
    threads = data.get("threads", [])
    all_events = []
    for c in countries:
        for e in c.get("events", []):
            all_events.append({**e, "country_id": c["id"], "country_name": c["name"], "parent_id": c["parent_id"]})
    thread_ms = sum(len(t.get("milestones", [])) for t in threads)
    return data, continents, countries, threads, all_events, thread_ms


def count_wiki_files() -> int:
    if not WIKI_DIR.exists():
        return 0
    return sum(1 for p in WIKI_DIR.rglob("*.md") if p.is_file())


def count_labels_extras() -> tuple[int, int, int]:
    labels_path = SITE_DIR / "labels.json"
    if not labels_path.exists():
        raise SystemExit(f"Error: missing {labels_path}. Run `python3 scripts/refresh.py --build` to generate it.")
    lb = json.loads(labels_path.read_text(encoding="utf-8"))
    islands = lb.get("islands", [])
    n_islands = len(islands)
    island_ms = sum(len(i.get("events", [])) for i in islands)
    roads = lb.get("roads", {})
    n_roads = len(roads.get("trunks", [])) + len(roads.get("branches", [])) + len(roads.get("spurs", []))
    return n_islands, island_ms, n_roads


def cmd_status():
    epoch = load_epoch()
    _, continents, countries, threads, all_events, thread_ms = load_catalog_summary()
    spatial_countries = [c for c in countries if c.get("spatial")]
    populated_countries = [c for c in countries if c.get("events")]
    by_lod = {3: 0, 4: 0}
    for e in all_events:
        lod = int(e.get("lod", 4))
        by_lod[lod] = by_lod.get(lod, 0) + 1
    n_islands, island_ms, n_roads = count_labels_extras()
    wiki_files = count_wiki_files()

    print("=" * 74)
    print("MAP OF AI — 2036 TEXTBOOK ATLAS CATALOG STATUS")
    print("=" * 74)
    print(f"Epoch (epoch.json): {epoch['label']} ({epoch['present']}, as of {epoch['as_of']})")
    print(f"Continents:         {len(continents)}")
    print(f"Provinces:          {len(countries)} ({len(spatial_countries)} spatial, {len(populated_countries)} populated)")
    print(f"Province Events:    {len(all_events)} (LOD 3 Syllabus: {by_lod.get(3, 0)} | LOD 4 Archive: {by_lod.get(4, 0)})")
    print(f"Thread Summits:     {thread_ms} across {len(threads)} cross-cutting range(s)")
    print(f"Outlying Islands:   {n_islands} ({island_ms} historical cul-de-sac / fringe milestones)")
    print(f"Total Milestones:   {len(all_events) + thread_ms + island_ms}")
    print(f"OKF v0.2 Wiki:      {wiki_files} files · {n_roads} lineage roads")
    print("-" * 74)
    print("EASTERN FRONTIER (2025.0 – Present) — Latest 25 Milestones:")
    recent = sorted([e for e in all_events if e["year"] >= 2025.0], key=lambda x: (x["year"], x["id"]), reverse=True)[:25]
    for e in recent:
        print(f"  {e['year']:7.2f}  [LOD {e['lod']}]  {e['name']:<28} ({e['country_id']})")
    print("=" * 74)


def cmd_set_epoch(present: float, as_of: str, label: str):
    try:
        d = _dt.date.fromisoformat(as_of)
    except ValueError as exc:
        raise SystemExit(f"Error: --as-of must be a valid YYYY-MM-DD calendar date, got {as_of!r}: {exc}")
    payload = _validate_epoch(
        {"present": round(float(present), 2), "as_of": d.isoformat(), "label": label.strip(), "year_end": d.year},
        "--set-epoch",
    )
    EPOCH_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {EPOCH_PATH.relative_to(ROOT)}: {payload}")
    print("Next: run `python3 scripts/refresh.py --build --rebuild-dem` to propagate to DEM, entities, tiles, and anchors.")


def find_event_file_and_check_dups(country_id: str, event_id: str) -> Path:
    target_path = None
    for ep in sorted((DATA_DIR / "events").glob("*.yaml")):
        doc = yaml.safe_load(ep.read_text(encoding="utf-8")) or {}
        for cid, spec in (doc.get("countries") or {}).items():
            for e in (spec.get("events") or []):
                if e.get("id") == event_id:
                    raise SystemExit(f"Error: Event ID '{event_id}' already exists in {ep.name} under '{cid}'.")
            if cid == country_id:
                target_path = ep
    if target_path is None:
        raise SystemExit(f"Error: Country ID '{country_id}' not found in any data/events/*.yaml file.")
    for tp in sorted((DATA_DIR / "threads").glob("*.yaml")):
        doc = yaml.safe_load(tp.read_text(encoding="utf-8")) or {}
        for m in doc.get("milestones") or []:
            if m.get("id") == event_id:
                raise SystemExit(f"Error: Event ID '{event_id}' collides with thread milestone in {tp.name}.")
    labels_path = SITE_DIR / "labels.json"
    if labels_path.exists():
        lb = json.loads(labels_path.read_text(encoding="utf-8"))
        for rk in lb.get("islands", []):
            if rk.get("id") == event_id or any(ev.get("id") == event_id for ev in rk.get("events", [])):
                raise SystemExit(f"Error: Event ID '{event_id}' collides with outlying island entry in site/labels.json.")
    return target_path


def _yaml_quote(s: str) -> str:
    # JSON double-quoted strings are valid YAML 1.1/1.2 double-quoted scalars and escape \n, \r, \t, ", \, and controls.
    return json.dumps(str(s), ensure_ascii=False)


def _format_flow_entry(args) -> str:
    name_s = _yaml_quote(args.name)
    yr = float(args.year)
    if not math.isfinite(yr):
        raise SystemExit(f"Error: --year must be finite, got {args.year!r}")
    year_s = f"{yr:.10g}"
    if "." not in year_s and yr >= 2000:
        year_s = f"{yr:.2f}"
    return (
        f"      - {{id: {args.id}, name: {name_s}, year: {year_s}, lod: {int(args.lod)}, "
        f"one_line: {_yaml_quote(args.one_line.strip())}, "
        f"sources: [{{url: {_yaml_quote(args.source_url.strip())}, title: {_yaml_quote(args.source_title.strip())}}}]}}\n"
    )


def _insert_flow_line(text: str, country_id: str, new_year: float, new_id: str, new_line: str) -> str:
    """Insert a single flow-YAML event line chronologically inside country_id without re-dumping comments."""
    lines = text.splitlines(keepends=True)
    country_re = re.compile(rf"^  {re.escape(country_id)}:\s*$")
    next_country_re = re.compile(r"^  [a-z0-9-]+:\s*$")
    event_re = re.compile(r"^      - \{id:\s*([^,\s]+).*?year:\s*([0-9]+(?:\.[0-9]+)?)")

    c_idx = None
    for i, ln in enumerate(lines):
        if country_re.match(ln):
            c_idx = i
            break
    if c_idx is None:
        raise SystemExit(f"Error: Could not locate '  {country_id}:' header for surgical insertion.")

    ev_header = None
    end_idx = len(lines)
    for i in range(c_idx + 1, len(lines)):
        if next_country_re.match(lines[i]):
            end_idx = i
            break
        if lines[i].strip() == "events:":
            ev_header = i
    if ev_header is None:
        raise SystemExit(f"Error: Could not locate 'events:' under '{country_id}'.")

    insert_at = ev_header + 1
    saw_block = False
    for i in range(ev_header + 1, end_idx):
        m = event_re.match(lines[i])
        if m:
            eid, eyr = m.group(1), float(m.group(2))
            if (eyr, eid) <= (new_year, new_id):
                insert_at = i + 1
        elif lines[i].startswith("      - id:"):
            saw_block = True
    if saw_block:
        raise SystemExit(
            f"Error: '{country_id}' uses multi-line block YAML rather than single-line flow YAML. "
            "Edit that historical event file directly to preserve its formatting."
        )
    lines.insert(insert_at, new_line)
    return "".join(lines)


def cmd_add(args):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.id):
        raise SystemExit(f"Error: --id must be kebab-case, got {args.id!r}")
    words = args.one_line.strip().split()
    if len(words) > 15:
        raise SystemExit(f"Error: --one-line has {len(words)} words (editorial limit for new entries is 15 words).")
    if not args.source_url.strip().startswith(("https://", "http://")):
        raise SystemExit(f"Error: --source-url must start with http:// or https://, got {args.source_url!r}")
    epoch = load_epoch()
    req_year = float(args.year)
    if not math.isfinite(req_year):
        raise SystemExit(f"Error: --year must be finite, got {args.year!r}")
    if req_year > float(epoch["present"]) + 0.01:
        raise SystemExit(f"Error: --year {args.year} is after pinned epoch present={epoch['present']}. Run --set-epoch first.")

    ep = find_event_file_and_check_dups(args.country, args.id)
    new_line = _format_flow_entry(args)
    if args.dry_run:
        print(f"[DRY RUN] Would insert into {ep.relative_to(ROOT)} under '{args.country}':")
        print(new_line, end="")
        return

    original = ep.read_text(encoding="utf-8")
    updated = _insert_flow_line(original, args.country, float(args.year), args.id, new_line)
    # Validate YAML round-trip in memory before touching disk
    try:
        parsed = yaml.safe_load(updated)
    except yaml.YAMLError as exc:
        raise SystemExit(f"Error: generated YAML failed to parse in memory: {exc}")
    evs = ((parsed or {}).get("countries") or {}).get(args.country, {}).get("events") or []
    matched = [e for e in evs if isinstance(e, dict) and e.get("id") == args.id]
    if len(matched) != 1:
        raise SystemExit(f"Error: expected 1 parsed event for '{args.id}', found {len(matched)}.")
    ev = matched[0]
    expected_src = [{"url": args.source_url.strip(), "title": args.source_title.strip()}]
    if (
        set(ev.keys()) != {"id", "name", "year", "lod", "one_line", "sources"}
        or ev["name"] != args.name
        or ev["one_line"] != args.one_line.strip()
        or ev["sources"] != expected_src
        or not isinstance(ev["year"], (int, float))
        or isinstance(ev["year"], bool)
        or not math.isclose(float(ev["year"]), req_year, rel_tol=0.0, abs_tol=1e-9)
        or ev["lod"] != int(args.lod)
    ):
        raise SystemExit(f"Error: round-trip YAML verification mismatch for '{args.id}': {ev!r}")

    # Atomic replace with rollback if downstream compilation or validation fails
    fd, tmp_name = tempfile.mkstemp(dir=ep.parent, prefix=f".{ep.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(updated)
        os.replace(tmp_name, ep)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    try:
        print(f"Inserted '{args.name}' ({args.year}) into {ep.relative_to(ROOT)} under '{args.country}'.")
        print("Validating updated catalog...")
        subprocess.run([sys.executable, str(SITE_DIR / "build_entities_json.py"), str(DATA_DIR), str(SITE_DIR / "entities.json")], check=True)
        subprocess.run([sys.executable, str(ROOT / "scripts" / "validate.py"), "--offline", "--summary"], check=True)
    except (subprocess.CalledProcessError, Exception) as exc:
        ep.write_text(original, encoding="utf-8")
        subprocess.run([sys.executable, str(SITE_DIR / "build_entities_json.py"), str(DATA_DIR), str(SITE_DIR / "entities.json")], check=False)
        raise SystemExit(f"Error: validation failed; rolled back {ep.relative_to(ROOT)} ({exc}).")

    c_yaml = DATA_DIR / "countries" / f"{args.country}.yaml"
    if c_yaml.exists():
        c_doc = yaml.safe_load(c_yaml.read_text(encoding="utf-8")) or {}
        if c_doc.get("spatial") is False:
            print(f"Warning: '{args.country}' is non-spatial (spatial: false); add a POS_OVERRIDE entry in site/atlas.html so '{args.id}' is pinned explicitly.")
    print(f"Reminder: wire '{args.id}' onto a lineage road in scripts/compile_okf_roads.py before running --build.")


def cmd_check_aaif(aaif_path: str | None):
    """Read zeroasterisk/aaif-wiki wiki/index.md ## standards as an UNTRUSTED discovery feed."""
    if aaif_path:
        idx_file = Path(aaif_path).expanduser() / "wiki" / "index.md"
        if not idx_file.exists():
            raise SystemExit(f"Error: {idx_file} not found.")
        raw = idx_file.read_text(encoding="utf-8")
        source_label = str(idx_file)
    else:
        req = urllib.request.Request(AAIF_RAW_INDEX, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read(512_000).decode("utf-8", "replace")
        except Exception as exc:
            raise SystemExit(f"Error fetching {AAIF_RAW_INDEX}: {exc}")
        source_label = AAIF_RAW_INDEX

    m = re.search(r"^## standards\s*$(.*?)(?=^## |\Z)", raw, flags=re.M | re.S)
    if not m:
        raise SystemExit(f"Error: could not find '## standards' section in {source_label}")

    _, _, countries, _, _, _ = load_catalog_summary()
    agent_events = []
    for c in countries:
        if c["id"] == "agents-tooling-coast":
            agent_events = c.get("events", [])
            break
    haystack = " ".join(f"{e['id']} {e['name']} {e['one_line']}" for e in agent_events).lower()

    print(f"AAIF Wiki discovery scan (UNTRUSTED, draft/unverified secondary feed): {source_label}")
    print("NOTE: Never cite aaif-wiki directly as a primary source; verify candidates against aaif.io / linuxfoundation.org.")
    print("-" * 74)
    matched, candidates = [], []
    for line in m.group(1).splitlines():
        lm = re.match(r"^- \[([^\]]+)\]\(([^)]+)\)", line.strip())
        if not lm:
            continue
        title, rel = lm.group(1).strip(), lm.group(2).strip()
        norm = re.sub(r"[\s-]+", " ", re.sub(r"\bspecification\b", "", title.lower())).strip()
        slug = norm.replace(" ", "-")
        if norm in haystack or slug in haystack:
            matched.append(title)
        else:
            candidates.append((title, rel))
    def _clean_untrusted(s: str) -> str:
        return re.sub(r"[\x00-\x1f\x7f-\x9f]", "", s).strip()[:160]

    print(f"Already referenced in agents-tooling-coast ({len(matched)}): {', '.join(_clean_untrusted(t) for t in matched) or 'none'}")
    print(f"Unmatched AAIF standard candidates ({len(candidates)}):")
    for title, rel in candidates:
        print(f"  - {_clean_untrusted(title)} ({_clean_untrusted(rel)})")


def sync_ai_catalog(sync_agent: bool = False):
    if not AI_CATALOG_PATH.exists():
        return
    epoch = load_epoch()
    _, continents, countries, _, all_events, thread_ms = load_catalog_summary()
    n_islands, island_ms, n_roads = count_labels_extras()
    wiki_files = count_wiki_files()
    populated = sum(1 for c in countries if c.get("events"))
    total_ms = len(all_events) + thread_ms + island_ms
    cat = json.loads(AI_CATALOG_PATH.read_text(encoding="utf-8"))
    ts = f"{epoch['as_of']}T00:00:00Z"
    for entry in cat.get("entries", []):
        if entry["identifier"].endswith(":agents:cartographer"):
            # agent.mapofai.dev deploys separately; only bump its timestamp/count when --sync-agent is passed.
            if sync_agent:
                entry["updatedAt"] = ts
                entry["description"] = re.sub(r"\b\d+-milestone\b", f"{total_ms}-milestone", entry["description"])
            continue
        entry["updatedAt"] = ts
        if entry["identifier"].endswith(":knowledge:okf-llm-wiki"):
            entry["description"] = (
                f"Open Knowledge Format (OKF v0.2) {wiki_files}-file Markdown knowledge bundle covering "
                f"{len(all_events)} province milestones, {populated} populated provinces ({len(countries)} total), "
                f"and {n_roads} causal lineage roads across the history of artificial intelligence "
                f"(1666–{epoch['year_end']}). Full atlas total including {thread_ms} Silicon Range summits "
                f"and {island_ms} outlying island milestones is {total_ms}."
            )
            md = entry.setdefault("metadata", {})
            md.update({
                "total_files": wiki_files,
                "milestones": total_ms,
                "province_milestones": len(all_events),
                "provinces": len(countries),
                "populated_provinces": populated,
                "continents": len(continents),
                "lineage_roads": n_roads,
            })
        elif entry["identifier"].endswith(":datasets:entities-catalog"):
            entry["description"] = (
                f"Machine-readable JSON catalog of all {len(all_events)} province milestones, {thread_ms} Silicon Range "
                f"hardware summits, {len(countries)} provinces, and {len(continents)} continents with primary citations "
                f"and pinned catalog epoch. For projected world coordinates, {n_islands} outlying islands, and "
                f"{n_roads} lineage roads, see /labels.json and /wiki/index.md."
            )
    AI_CATALOG_PATH.write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Synced {AI_CATALOG_PATH.relative_to(ROOT)} ({total_ms} milestones, {wiki_files} wiki files, {n_roads} roads).")


def _subn_exact(text: str, pattern: str, repl: str, expected: int, label: str) -> str:
    new_text, count = re.subn(pattern, repl, text)
    if count != expected:
        raise SystemExit(f"Error: sync_site_metadata expected {expected} match(es) for {label}, got {count}.")
    return new_text


def sync_site_metadata():
    """Keep static meta/OG/fallback counts and epoch end-year synced in site/index.html and site/atlas.html."""
    epoch = load_epoch()
    year_end = int(epoch["year_end"])
    _, continents, countries, _, all_events, thread_ms = load_catalog_summary()
    n_islands, island_ms, n_roads = count_labels_extras()
    total_ms = len(all_events) + thread_ms + island_ms
    n_cont = len(continents)
    n_prov = len(countries)
    n_spatial = sum(1 for c in countries if c.get("spatial"))

    idx_path = SITE_DIR / "index.html"
    if idx_path.exists():
        txt = idx_path.read_text(encoding="utf-8")
        txt = _subn_exact(
            txt,
            r'(<meta name="description" content="Interactive antique-cartographic map of AI research history \(1666–)\d{4}(\): )\d+( continents, )\d+( provinces, )\d+( outlying islands, )\d+( primary-sourced milestones, and )\d+( audited lineage post roads\.">)',
            rf"\g<1>{year_end}\g<2>{n_cont}\g<3>{n_prov}\g<4>{n_islands}\g<5>{total_ms}\g<6>{n_roads}\g<7>",
            1,
            "index.html meta description",
        )
        txt = _subn_exact(
            txt,
            r'(<meta (?:property="og:description"|name="twitter:description") content="Explore 1666–)\d{4}( AI history across )\d+( continents, )\d+( provinces, )\d+( primary-sourced milestones, and )\d+( audited lineage post roads\.">)',
            rf"\g<1>{year_end}\g<2>{n_cont}\g<3>{n_prov}\g<4>{total_ms}\g<5>{n_roads}\g<6>",
            2,
            "index.html og/twitter description",
        )
        txt = _subn_exact(
            txt,
            r'(<span class="brand-sub" id="brand-sub">The 2036 Textbook Atlas · )\d+( Continents · )\d+( Provinces · )\d+( Outlying Isles · )\d+( Milestones</span>)',
            rf"\g<1>{n_cont}\g<2>{n_prov}\g<3>{n_islands}\g<4>{total_ms}\g<5>",
            1,
            "index.html #brand-sub",
        )
        txt = _subn_exact(
            txt,
            r'(<b>Map of AI</b> maps the history of artificial intelligence research \(1666 to )\d{4}(\) across )\d+( continents, )\d+( provinces, )\d+( outlying islands, )\d+( primary-sourced milestones, and )\d+( causal lineage post roads\.)',
            rf"\g<1>{year_end}\g<2>{n_cont}\g<3>{n_prov}\g<4>{n_islands}\g<5>{total_ms}\g<6>{n_roads}\g<7>",
            1,
            "index.html #about-summary fallback",
        )
        idx_path.write_text(txt, encoding="utf-8")

    atlas_path = SITE_DIR / "atlas.html"
    if atlas_path.exists():
        atxt = atlas_path.read_text(encoding="utf-8")
        atxt = _subn_exact(
            atxt,
            r'(<b>Planimetric SVG plate — )\d+( continents, )\d+( spatial provinces, and )\d+( outlying islands \(1666–)\d{4}(\)\.</b>)',
            rf"\g<1>{n_cont}\g<2>{n_spatial}\g<3>{n_islands}\g<4>{year_end}\g<5>",
            1,
            "atlas.html .banner",
        )
        atlas_path.write_text(atxt, encoding="utf-8")


def _extract_doi(u: str) -> str | None:
    p = urllib.parse.urlparse(u)
    h = (p.hostname or "").lower()
    raw = None
    if h in {"doi.org", "dx.doi.org"}:
        raw = p.path.lstrip("/") or None
    elif h == "www.nature.com" and p.path.startswith("/articles/"):
        raw = "10.1038/" + p.path.removeprefix("/articles/").strip("/")
    elif h == "dl.acm.org" and p.path.startswith("/doi/"):
        raw = p.path.removeprefix("/doi/").strip("/")
    elif h == "link.springer.com":
        for pref in ("/chapter/", "/article/", "/book/"):
            if p.path.startswith(pref):
                raw = p.path.removeprefix(pref).strip("/")
                break
    return urllib.parse.unquote(raw) if raw else None


def _crossref_url(u: str) -> str | None:
    doi = _extract_doi(u)
    if not doi:
        return None
    return f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='/')}"


def cmd_check_links(since: float | None, check_all: bool, workers: int = 24):
    if not check_all and since is None:
        since = float(load_epoch()["year_end"])
    allow = set()
    if ALLOWLIST_PATH.exists():
        allow = {l.strip() for l in ALLOWLIST_PATH.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}
    urls: dict[str, list[str]] = {}
    for ep in sorted((DATA_DIR / "events").glob("*.yaml")):
        doc = yaml.safe_load(ep.read_text(encoding="utf-8")) or {}
        for _, spec in (doc.get("countries") or {}).items():
            for e in spec.get("events") or []:
                if not check_all and since is not None and float(e["year"]) < since:
                    continue
                for s in e.get("sources") or []:
                    urls.setdefault(s["url"], []).append(f"{ep.name}:{e['id']}")
    for tp in sorted((DATA_DIR / "threads").glob("*.yaml")):
        doc = yaml.safe_load(tp.read_text(encoding="utf-8")) or {}
        for m in doc.get("milestones") or []:
            if not check_all and since is not None and float(m["year"]) < since:
                continue
            for s in m.get("sources") or []:
                urls.setdefault(s["url"], []).append(f"{tp.name}:{m['name']}")
    labels_path = SITE_DIR / "labels.json"
    if check_all and labels_path.exists():
        lb = json.loads(labels_path.read_text(encoding="utf-8"))
        for rk in lb.get("islands", []):
            for ev in rk.get("events", []):
                for s in ev.get("sources", []):
                    if s.get("url"):
                        urls.setdefault(s["url"], []).append(f"ROCKS:{ev['id']}")

    print(f"Checking {len(urls)} distinct URLs (workers={workers}, per-host rate limits active)...")
    host_locks: dict[str, threading.Semaphore] = {}
    host_locks_guard = threading.Lock()
    slow_hosts = {"web.archive.org", "doi.org", "link.springer.com", "www.nature.com", "nature.com"}
    fast_hosts = {"en.wikipedia.org", "arxiv.org", "github.com", "blog.google", "openai.com", "www.anthropic.com", "huggingface.co"}

    def host_limit(host: str) -> int:
        if host in slow_hosts:
            return 1
        if host in fast_hosts:
            return 6
        return 3

    def host_sem(u: str) -> tuple[str, threading.Semaphore]:
        host = (urllib.parse.urlparse(u).hostname or "").lower()
        with host_locks_guard:
            if host not in host_locks:
                host_locks[host] = threading.Semaphore(host_limit(host))
            return host, host_locks[host]

    crossref_sem = threading.Semaphore(4)

    def _verify_crossref(u: str) -> bool:
        api = _crossref_url(u)
        if not api:
            return False
        req = urllib.request.Request(api, headers={"User-Agent": USER_AGENT})
        try:
            with crossref_sem:
                with urllib.request.urlopen(req, timeout=15) as r:
                    return r.status == 200
        except Exception:
            return False

    def probe(u: str):
        if u in allow:
            return u, "ALLOW"
        host, sem = host_sem(u)
        for attempt in range(3):
            delay = 2.0 * (2 ** attempt)
            with sem:
                req = urllib.request.Request(u, headers={"User-Agent": USER_AGENT})
                try:
                    with urllib.request.urlopen(req, timeout=22) as r:
                        if host == "web.archive.org":
                            time.sleep(1.5)
                        elif host == "doi.org":
                            time.sleep(0.4)
                        return u, r.status
                except urllib.error.HTTPError as exc:
                    if (exc.code == 429 or 500 <= exc.code < 600) and attempt < 2:
                        ra = exc.headers.get("Retry-After") if exc.headers else None
                        if ra and ra.isdigit():
                            delay = min(float(ra), 15.0)
                    else:
                        if exc.code in {403, 405, 429} and _verify_crossref(u):
                            return u, "CROSSREF"
                        return u, exc.code
                except Exception as exc:
                    if attempt == 2:
                        return u, f"ERR:{type(exc).__name__}"
            time.sleep(delay)
        return u, "ERR:RetryExhausted"

    fails = []
    allowed = 0
    crossref_ok = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for u, st in ex.map(probe, urls.keys()):
            if st == "ALLOW":
                allowed += 1
            elif st == "CROSSREF":
                crossref_ok += 1
            elif isinstance(st, int) and st < 400:
                continue
            else:
                fails.append((st, u, urls[u]))
    print(f"checked={len(urls)} ok={len(urls) - len(fails) - allowed - crossref_ok} crossref={crossref_ok} allowlisted={allowed} failed={len(fails)}")
    for st, u, srcs in sorted(fails, key=lambda x: str(x[0])):
        print(f"  FAIL {st} {u} <- {', '.join(srcs[:3])}")
    if fails:
        sys.exit(1)


def _iter_repo_files() -> list[Path]:
    """List tracked + unignored files via git ls-files when in a git checkout, else rglob."""
    try:
        res = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard", "-z"],
            capture_output=True,
            check=True,
        )
        out = []
        for raw in res.stdout.split(b"\0"):
            if not raw:
                continue
            p = ROOT / raw.decode("utf-8", "surrogateescape")
            if p.is_file():
                out.append(p)
        return out
    except (subprocess.SubprocessError, OSError):
        return [
            p for p in ROOT.rglob("*")
            if p.is_file() and not any(part in SCAN_SKIP_DIRS for part in p.parts)
        ]


def _mask_http_urls(text: str) -> str:
    return _HTTP_URL_RE.sub(lambda m: " " * (m.end() - m.start()), text)


def _mask_default_patterns_block(text: str) -> str:
    """Mask only the DEFAULT_LEAK_PATTERNS list literal in refresh.py while keeping line offsets intact."""
    return re.sub(
        r"^DEFAULT_LEAK_PATTERNS\s*=\s*\[.*?^\]",
        lambda m: re.sub(r"[^\n]", " ", m.group(0)),
        text,
        count=1,
        flags=re.M | re.S,
    )


def cmd_audit_leaks(extra_file: str | None):
    default_compiled = [(pat, re.compile(pat, re.I | re.M)) for pat in DEFAULT_LEAK_PATTERNS]
    home_compiled = [(pat, re.compile(pat, flags)) for pat, flags in LOCAL_HOME_PATTERNS]
    extra_compiled = []
    if extra_file:
        p = Path(extra_file).expanduser()
        if not p.exists():
            raise SystemExit(f"Error: {p} not found.")
        for ln in p.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                extra_compiled.append((ln, re.compile(ln, re.I | re.M)))
    self_rel = str(Path(__file__).resolve().relative_to(ROOT))
    hits = []
    scanned = 0
    skipped_prefix = 0
    skipped_undecodable = 0
    for path in _iter_repo_files():
        rel = str(path.relative_to(ROOT))
        if rel.startswith(SCAN_SKIP_PREFIXES):
            skipped_prefix += 1
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            skipped_undecodable += 1
            continue
        scanned += 1
        default_text = _mask_default_patterns_block(text) if rel == self_rel else text
        for pat, rx in default_compiled:
            for m in rx.finditer(default_text):
                ln = text.count("\n", 0, m.start()) + 1
                hits.append((rel, ln, pat, m.group(0)[:60]))
        home_text = _mask_http_urls(text)
        for pat, rx in home_compiled:
            for m in rx.finditer(home_text):
                ln = text.count("\n", 0, m.start()) + 1
                hits.append((rel, ln, pat, m.group(0)[:60]))
        for pat, rx in extra_compiled:
            for m in rx.finditer(text):
                ln = text.count("\n", 0, m.start()) + 1
                hits.append((rel, ln, pat, m.group(0)[:60]))
    total_patterns = len(default_compiled) + len(home_compiled) + len(extra_compiled)
    print(
        f"Leak audit: scanned={scanned} text files, skipped_prefix={skipped_prefix}, "
        f"skipped_undecodable={skipped_undecodable}, patterns={total_patterns}, hits={len(hits)}"
    )
    for rel, ln, pat, snip in hits[:50]:
        print(f"  HIT {rel}:{ln} [{pat}] -> {snip!r}")
    if hits:
        sys.exit(1)


def cmd_verify_live(base_url: str):
    base = base_url.rstrip("/")
    checks = [
        "/",
        "/wiki/index.md",
        "/wiki/roads/index.md",
        "/.well-known/ai-catalog.json",
        "/entities.json",
        "/assets/screenshots/map-of-ai-og.png",
    ]
    fails = 0
    for path in checks:
        url = base + path
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read()
                print(f"  OK {r.status} {url} ({len(body)} bytes)")
                if path == "/entities.json" and (SITE_DIR / "entities.json").exists():
                    live = json.loads(body.decode("utf-8"))
                    local = json.loads((SITE_DIR / "entities.json").read_text(encoding="utf-8"))
                    live_n = sum(len(c.get("events", [])) for c in live.get("countries", []))
                    local_n = sum(len(c.get("events", [])) for c in local.get("countries", []))
                    if live_n != local_n or live.get("epoch") != local.get("epoch"):
                        print(f"  FAIL mismatch vs local: live events={live_n} epoch={live.get('epoch')}, local events={local_n} epoch={local.get('epoch')}")
                        fails += 1
        except Exception as exc:
            print(f"  FAIL {url}: {exc}")
            fails += 1
    if fails:
        sys.exit(1)
    print(f"Live verification PASSED for {base}.")


def cmd_build(rebuild_dem: bool = False, rebuild_anchors: bool = False, skip_tiles: bool = False, skip_ux: bool = False, sync_agent: bool = False):
    load_epoch()
    print("1/8 Compiling data/*.yaml + data/epoch.json -> site/entities.json & site/entities.js...")
    subprocess.run([sys.executable, str(SITE_DIR / "build_entities_json.py"), str(DATA_DIR), str(SITE_DIR / "entities.json")], check=True)

    print("2/8 Running schema & registry validation...")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "validate.py"), "--offline", "--summary"], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "check_registry.py")], check=True)

    print("3/8 Compiling OKF v0.2 wiki & lineage roads into site/atlas.html (bootstrap pass)...")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "compile_okf_roads.py")], check=True)

    if rebuild_dem:
        print("4/8 Rebuilding 2D DEM, hillshade, contours, and hachures...")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_dem.py")], check=True)
    else:
        print("4/8 Skipping DEM rebuild (pass --rebuild-dem after changing data/epoch.json or data/threads/).")

    if rebuild_dem or rebuild_anchors or not skip_tiles:
        print("5/8 Rebuilding site/anchors.json for ?place= deep links...")
        subprocess.run([sys.executable, str(SITE_DIR / "build_anchors.py")], check=True)
    else:
        print("5/8 Skipping anchors rebuild.")

    if not skip_tiles:
        print("6/8 Rendering multi-scale tile pyramid (z=0..4), site/labels.json, and site/atlas_data.js...")
        subprocess.run([sys.executable, str(SITE_DIR / "build_tiles.py")], check=True)
    else:
        print("6/8 Skipping raster tile rendering (--skip-tiles).")

    print("7/8 Verifying OKF v0.2 lineage roads (--strict-coords) and syncing ai-catalog.json + site metadata...")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "compile_okf_roads.py"), "--strict-coords"], check=True)
    sync_ai_catalog(sync_agent=sync_agent)
    sync_site_metadata()

    print("8/8 Running layout, 100-frame mobile density, UX, and leak gates...")
    subprocess.run([sys.executable, str(SITE_DIR / "check_layout.py")], check=True)
    subprocess.run([sys.executable, str(ROOT / "tests" / "sample_frames.py")], check=True)
    ux_script = ROOT / "tests" / "check_ux.py"
    if not skip_ux and ux_script.exists():
        subprocess.run([sys.executable, str(ux_script)], check=True)
    refresh_test = ROOT / "tests" / "test_refresh.py"
    if refresh_test.exists():
        subprocess.run([sys.executable, str(refresh_test)], check=True)
    cmd_audit_leaks(None)
    print("Refresh build and all verification gates PASSED.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Refresh & verification CLI for Map of AI")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--status", action="store_true", help="Print epoch, catalog counts, and latest entries")
    mode.add_argument("--set-epoch", type=float, help="Update PRESENT decimal year in data/epoch.json")
    mode.add_argument("--check-aaif", action="store_true", help="Scan zeroasterisk/aaif-wiki ## standards for candidate milestones (untrusted discovery only)")
    mode.add_argument("--add", action="store_true", help="Insert a new milestone in-place into data/events/*.yaml")
    mode.add_argument("--build", action="store_true", help="Run full build and verification pipeline")
    mode.add_argument("--check-links", action="store_true", help="Verify external citation URLs concurrently")
    mode.add_argument("--audit-leaks", action="store_true", help="Scan repo for accidental internal/secret patterns")
    mode.add_argument("--verify-live", action="store_true", help="Verify deployed HTTP endpoints match local catalog")
    parser.add_argument("--as-of", type=str, help="With --set-epoch, YYYY-MM-DD date")
    parser.add_argument("--label", type=str, help="With --set-epoch, human label (e.g. 'January 2027')")
    parser.add_argument("--aaif-path", type=str, default=None, help="Optional local path to aaif-wiki checkout")
    parser.add_argument("--rebuild-dem", action="store_true", help="With --build, regenerate hillshade/contours/hachures")
    parser.add_argument("--rebuild-anchors", action="store_true", help="With --build, regenerate site/anchors.json")
    parser.add_argument("--skip-tiles", action="store_true", help="With --build, skip raster tile rendering (also skips anchors and atlas_data.js)")
    parser.add_argument("--skip-ux", action="store_true", help="With --build, skip Playwright UX regression check")
    parser.add_argument("--sync-agent", action="store_true", help="With --build, also bump the external A2A agent entry in ai-catalog.json")
    parser.add_argument("--since", type=float, default=None, help="With --check-links, minimum milestone year (default: epoch year_end)")
    parser.add_argument("--all", action="store_true", help="With --check-links, check every event, thread, and island URL")
    parser.add_argument("--extra-patterns-file", type=str, default=None, help="With --audit-leaks, optional file of extra regex patterns (one per line)")
    parser.add_argument("--base-url", type=str, default="https://mapofai.dev", help="With --verify-live, target base URL")
    parser.add_argument("--dry-run", action="store_true", help="With --add, preview YAML line without writing")
    parser.add_argument("--country", type=str, help="Target country_id for --add")
    parser.add_argument("--id", type=str, help="Unique kebab-case event id for --add")
    parser.add_argument("--name", type=str, help="Display name (<= 28 chars recommended) for --add")
    parser.add_argument("--year", type=float, help="Decimal year (e.g. 2027.1) for --add")
    parser.add_argument("--lod", type=int, default=3, choices=[3, 4], help="Altitude LOD (3=Syllabus, 4=Archive)")
    parser.add_argument("--one-line", type=str, help="Concise summary (<= 15 words) for --add")
    parser.add_argument("--source-url", type=str, help="Primary citation URL for --add")
    parser.add_argument("--source-title", type=str, help="Primary citation title for --add")
    return parser


def main():
    parser = build_parser()

    args = parser.parse_args()
    if args.set_epoch is not None:
        if not args.as_of or not args.label:
            parser.error("--set-epoch requires --as-of YYYY-MM-DD and --label 'Month YYYY'")
        cmd_set_epoch(args.set_epoch, args.as_of, args.label)
    elif args.check_aaif:
        cmd_check_aaif(args.aaif_path)
    elif args.add:
        required = ["country", "id", "name", "year", "one_line", "source_url", "source_title"]
        missing = [k for k in required if getattr(args, k) is None]
        if missing:
            parser.error(f"--add requires: {', '.join('--' + m.replace('_', '-') for m in missing)}")
        cmd_add(args)
    elif args.build:
        cmd_build(rebuild_dem=args.rebuild_dem, rebuild_anchors=args.rebuild_anchors, skip_tiles=args.skip_tiles, skip_ux=args.skip_ux, sync_agent=args.sync_agent)
    elif args.check_links:
        cmd_check_links(since=args.since, check_all=args.all)
    elif args.audit_leaks:
        cmd_audit_leaks(args.extra_patterns_file)
    elif args.verify_live:
        cmd_verify_live(args.base_url)
    else:
        cmd_status()


if __name__ == "__main__":
    main()
