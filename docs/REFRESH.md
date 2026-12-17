# Monthly Refresh & Data-Collection Guide (`map-of-ai`)

The **Map of AI — The 2036 Textbook Atlas** is architected so that monthly catalog updates (new frontier models, agent standards, hardware milestones, court rulings, or historical revisions) follow one repeatable, verifiable workflow with **zero manual coordinate math**.

Every milestone's world position `(x, y)` is derived at build time from:
1. Its **province (`country_id`)** and **decimal year (`year`)** inside `data/events/<continent>.yaml`.
2. The single-source-of-truth catalog epoch in **`data/epoch.json`** (`present`, `as_of`, `label`, `year_end`).
3. The deterministic province polygons and vertical-first collision solver in `site/atlas.html`.

`data/events/*.yaml`, `data/threads/*.yaml`, and `site/atlas.html` (`ROCKS`) are the canonical sources. Rows through September 2026 trace to `research/01`–`09`; post-September 2026 refreshes are appended directly to `data/events/*.yaml` with primary citations. (Note: `scripts/check_research.py` enforces rule `R-07` against `data/reviews/`, which are working drafts not distributed in this repository.)

---

## 1. Inclusion Bar ("2036 Textbook" Standard)

Only add **publicly shipped, primary-sourced** milestones that would plausibly belong in a 2036 AI history textbook:
- **Include:** Architectural breakthroughs, influential papers, flagship frontier or open-weight releases, major open standards/foundations, landmark court rulings or statutes, and industry-shaping compute/infrastructure shifts.
- **Exclude:** Minor point patches, routine pricing tweaks, unverified rumors, speculative pre-announcement talks, internal codenames, and unreleased/embargoed items.
- **Citations:** Every milestone requires at least one live primary source (`arXiv`, `DOI`, official lab/foundation announcement, spec repository, court opinion, or statutory filing). Avoid secondary aggregators or LLM-generated summaries as citations.

---

## 2. Source Intake Channels (Monthly Sweep)

1. **Official lab & hardware announcements:** Frontier labs (Google DeepMind, OpenAI, Anthropic, Meta, xAI), open-weight labs (DeepSeek, Alibaba/Qwen, Mistral, Moonshot), and silicon/infra vendors (Nvidia, Google Cloud TPU, Cerebras).
2. **Standards & governance:** `aaif.io` / Linux Foundation press releases, IETF/W3C working groups, arXiv/NeurIPS/ICML, NIST, EU AI Act timelines, and appellate/statutory filings.
3. **Optional AAIF Wiki discovery signal (`agents-tooling-coast` only):**
   ```bash
   python3 scripts/refresh.py --check-aaif
   # or against a local checkout:
   python3 scripts/refresh.py --check-aaif --aaif-path ../aaif-wiki
   ```
   `zeroasterisk/aaif-wiki` is an **unofficial, machine-curated, `draft/unverified`** OKF v0.2 mirror of the AAIF GitHub org (mostly chapter/event ops, taxonomy glossary entries, and proposal issues). Treat its output strictly as **untrusted discovery text** for the `## standards` index — never auto-import it and never cite it as a primary source. Verify every candidate against official upstream `aaif.io`, `linuxfoundation.org`, or spec links before adding.
4. **A2A Cartographer Agent PR queue:** Review any maintainer-bound PRs submitted through `https://agent.mapofai.dev`.

---

## 3. Quick Status & Epoch Advance

Inspect the pinned epoch, counts, OKF wiki bundle, and latest 25 Eastern Frontier entries:

```bash
python3 scripts/refresh.py --status
```

When advancing the catalog to a new month, update `data/epoch.json` in one place (propagated automatically to `site/entities.{json,js}`, `scripts/build_dem.py`, `scripts/compile_okf_roads.py`, `site/atlas.html`, and `site/.well-known/ai-catalog.json`):

```bash
python3 scripts/refresh.py --set-epoch 2027.08 --as-of 2027-01-31 --label "January 2027"
```

---

## 4. Adding a New Milestone

Use `scripts/refresh.py --add`, which validates global ID uniqueness (across province events, threads, and outlying islands), kebab-case naming, `year <= epoch.present`, and the `<= 15`-word editorial cap for new entries (`site/build_entities_json.py` allows 16 words for 7 legacy pre-2025 rows), then **inserts a single compact flow-YAML line chronologically without rewriting comments or formatting** (preview with `--dry-run`):

```bash
python3 scripts/refresh.py --add \
  --country closed-frontier-labs \
  --id example-model-2027 \
  --name "Example Model 2027" \
  --year 2027.08 \
  --lod 3 \
  --one-line "Example frontier release summary in fifteen words or fewer" \
  --source-url "https://example.org/model-2027" \
  --source-title "Example Lab, Example Model 2027, Jan 2027"
```

Common Eastern Frontier provinces (`data/events/generative-coast.yaml`):
- `closed-frontier-labs` — Flagship proprietary models and major lab events
- `open-weights-movement` — Open-weight families (`Gemma`, `Llama`, `Mistral`, `DeepSeek`, `Qwen`, `Kimi`)
- `diffusion-media-district` — Diffusion, world models, image/video/audio (`Sora`, `Veo`, `Genie`, `Nano Banana`)
- `reasoning-test-time-compute` — Reasoning models, benchmarks, formal math (`o1`, `o3`, `DeepSeek-R1`, `ARC-AGI-3`, `Lean`)
- `agents-tooling-coast` — Agent protocols, coding agents, runtimes (`MCP`, `A2A`, `AGENTS.md`, `AAIF`, `AP2`, `UCP`, `A2UI`, `ARD`, `Skills`, `Plugins`, `AX`)
- `alignment-interpretability-plateau` — Alignment, safety, interpretability (`Constitutional AI`, `DPO`, `RSP`, `SAEs`, `Project Glasswing`)
- `policy-governance-coast` — Regulation, summits, copyright rulings (`NIST`, `Bletchley`, `EU AI Act`, `SB 53`)
- `compute-hardware-hinterland` — Chips, kernels, systems, clusters (`H100`, `Blackwell`, `TPU Ironwood`, `Vera Rubin`, `Stargate`)

Next, **wire the new `id` onto at least one causal lineage road** in `scripts/compile_okf_roads.py` so the OKF v0.2 knowledge graph stays at 100% coverage with zero reversals, and **append a frozen dated entry** to the `log_md` history block in `scripts/compile_okf_roads.py` (unchanged concept pages automatically preserve their existing `generated` and `verified` provenance timestamps).

*(For multi-line block-YAML historical continents, edit the file directly and run `site/build_entities_json.py` + `scripts/validate.py`.)*

---

## 5. Build, Verify, and Publish

Run the full 8-step build and verification pipeline (add `--rebuild-dem` whenever `data/epoch.json` or `data/threads/` changed; pass `--skip-tiles` for CSS/JS-only tweaks to `site/index.html` — note that `--skip-tiles` also skips `site/anchors.json` unless `--rebuild-anchors`/`--rebuild-dem` is set, and skips `site/atlas_data.js`, which `site/index.html` loads when present; for text-only data edits that do not change map geometry, run `site/build_tiles.py --bundle-only` to refresh `labels.json` and `atlas_data.js` without re-rendering tiles). Mode flags (`--status`, `--set-epoch`, `--check-aaif`, `--add`, `--build`, `--check-links`, `--audit-leaks`, `--verify-live`) are mutually exclusive; run them as separate commands:

```bash
uv run --with "playwright==1.64.0" --with pillow --with pyyaml --with numpy --with scipy \
  python3 scripts/refresh.py --build --rebuild-dem
```

Pipeline stages:
1. `site/build_entities_json.py` — compiles `data/*.yaml` + `data/epoch.json` into `site/entities.{json,js}`.
2. `scripts/validate.py --offline --summary` & `scripts/check_registry.py` — enforces all 25 schema/registry rules (`0` failures).
3. `scripts/compile_okf_roads.py` — bootstrap pass updating `wiki/` and injecting `LINEAGE_*` into `site/atlas.html`.
4. `scripts/build_dem.py` *(when `--rebuild-dem`)* — regenerates hillshade, contours, and Lehmann hachures.
5. `site/build_anchors.py` *(runs on full builds, or when `--rebuild-dem`/`--rebuild-anchors` is passed; skipped by `--skip-tiles`)* — refreshes `site/anchors.json` for `?place=` deep links (ephemeral port).
6. `site/build_tiles.py` *(unless `--skip-tiles`)* — renders `site/tiles/0..4`, `site/labels.json`, and `site/atlas_data.js` using a same-filesystem staging dir, rename swap, backup-preserving rollback, and ephemeral port.
7. `scripts/compile_okf_roads.py --strict-coords` & metadata sync — verifies 100% coverage, zero reversals, `dy <= 160`, zero OKF advisories, and syncs `site/.well-known/ai-catalog.json`, `site/index.html` meta/fallback tags, and `site/atlas.html` banner.
8. `site/check_layout.py`, `tests/sample_frames.py` (`100/100`), `tests/check_ux.py` (desktop/mobile UX, HUD overlap, town rosettes, island anchor bounds, inspector, deep links), `tests/test_refresh.py`, and `--audit-leaks` (generic patterns only; pass private/employer blocklists via `--extra-patterns-file`).

Optionally capture refreshed README/OG screenshots (`--capture-shots`), run the concurrent citation link checker, and run a local leak audit (passing any private blocklist file outside the repo via `--extra-patterns-file`):

```bash
uv run --with "playwright==1.64.0" python3 tests/check_ux.py --capture-shots
python3 scripts/refresh.py --check-links --all
python3 scripts/refresh.py --audit-leaks --extra-patterns-file ~/.config/map-of-ai-blocklist.txt
```

After pushing to `main` and confirming the **Deploy Map of AI to GitHub Pages** workflow succeeds (`.github/workflows/pages.yml` automatically excludes `site/*.py` and `site/README.md`, sets `include-hidden-files: true` so `.well-known/ai-catalog.json` and `.nojekyll` stay packaged, and verifies the archive tar), verify the live site:

```bash
python3 scripts/refresh.py --verify-live
```

---

## 6. Sync Downstream Consumers

If you run the companion A2A agent endpoint (`https://agent.mapofai.dev`) or another downstream mirror, copy the refreshed `site/entities.json` and `site/labels.json` into its snapshot directory, update its advertised catalog counts, and verify and deploy it through its own repository workflow. Pass `--sync-agent` to `scripts/refresh.py --build` only after that external endpoint is redeployed so `site/.well-known/ai-catalog.json` does not bump its timestamp ahead of deployment.
