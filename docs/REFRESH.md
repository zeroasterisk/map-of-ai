# Monthly Refresh Guide (`map-of-ai`)

The **Map of AI — The 2036 Textbook Atlas** is architected so that monthly catalog updates (new frontier models, agent protocols, hardware summits, or archival citations) require **zero manual coordinate math**.

Every milestone's world position `(x, y)` is automatically derived at build time from:
1. Its **province (`country_id`)** and **decimal year (`year`)** inside `data/events/<continent>.yaml`.
2. The deterministic Voronoi-treemap province polygon and multi-scale collision solver in `site/atlas.html` (`placeLod()`).

---

## 1. Quick Status Check

To inspect current catalog totals and the 25 most recent milestones on the Eastern Frontier (`2025.0–Present`):

```bash
python3 scripts/refresh.py --status
```

---

## 2. Adding a New Milestone

### Option A: Via `scripts/refresh.py --add` (Recommended)

Run `scripts/refresh.py --add` with the target province ID, decimal year (`YYYY + (month - 1)/12`), LOD (`3` for Syllabus headline, `4` for Archive detail), a `<= 15`-word `one_line` summary, and a primary source citation:

```bash
python3 scripts/refresh.py --add \
  --country closed-frontier-labs \
  --id example-model-2027 \
  --name "Example Model 2027" \
  --year 2027.1 \
  --lod 3 \
  --one-line "Example frontier release summary in fifteen words or fewer" \
  --source-url "https://example.org/model-2027" \
  --source-title "Example Lab, Example Model 2027, Feb 2027"
```

Common Eastern Frontier target provinces (`--country`, all in `data/events/generative-coast.yaml`):
- **Closed Frontier Labs & Flagship Releases**: `closed-frontier-labs`
- **Open-Weights Ecosystem (`Gemma`, `Llama`, `Mistral`, `DeepSeek`, `Qwen`, `Kimi`)**: `open-weights-movement`
- **Diffusion, World Models & Generative Media (`Sora`, `Veo`, `Genie`, `Nano Banana`)**: `diffusion-media-district`
- **Reasoning & Test-Time Compute (`o1`, `o3`, `DeepSeek-R1`, `ARC-AGI-3`, `Lean`)**: `reasoning-test-time-compute`
- **Agentic Protocols, Coding Agents & Runtimes (`MCP`, `A2A`, `AP2`, `UCP`, `A2UI`, `ARD`, `Skills`, `Plugins`, `AX`, `AAIF`)**: `agents-tooling-coast`
- **Alignment, Safety & Interpretability (`Constitutional AI`, `DPO`, `RSP`, `SAEs`, `Project Glasswing`)**: `alignment-interpretability-plateau`
- **Policy, Governance & Regulation (`NIST`, `Bletchley`, `EU AI Act`, `SB 53`)**: `policy-governance-coast`
- **Compute & Hardware Hinterland (`H100`, `Blackwell`, `TPU Ironwood`, `Vera Rubin`, `Stargate`)**: `compute-hardware-hinterland`

After adding a milestone, wire its `id` onto at least one lineage road in `scripts/compile_okf_roads.py` so the OKF v0.2 knowledge graph stays at 100% coverage. When advancing the catalog epoch, bump `PRESENT` to the same decimal year in both `site/atlas.html` and `scripts/build_dem.py`, then regenerate the DEM (`scripts/build_dem.py`).

### Option B: Direct YAML Edit

Edit the corresponding `data/events/<continent>.yaml` file directly. Every event entry follows this schema:

```yaml
      - {id: gemini4-argon-2026, name: Gemini 4 Argon, year: 2026.78, lod: 3, one_line: "Gemini 4 Argon (preview 30 Sep, GA 13 Oct 2026): 1M unified context", sources: [{url: https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-argon/, title: "Google, Introducing Gemini 4 Argon, 30 Sep 2026"}]}
```

**Schema Rules (`scripts/validate.py`)**:
1. `year` must fall within the parent province's `time_range.start` and `time_range.end` (provinces with `end: present` automatically accept dates up to `current_year + 1`).
2. `one_line` must be **15 words or fewer**.
3. `sources` must contain at least one `{url, title}` citation.

---

## 3. Rebuilding Tiles & Running All Verification Gates

After adding or updating entries, run the full build and verification pipeline:

```bash
uv run --with pillow --with playwright --with pyyaml python3 scripts/refresh.py --build
```

This executes six deterministic steps:
1. **`site/build_entities_json.py`**: Compiles `data/continents/*.yaml`, `data/countries/*.yaml`, `data/events/*.yaml`, and `data/threads/*.yaml` into `site/entities.json` and `site/entities.js`.
2. **`scripts/validate.py --offline --summary` & `scripts/check_registry.py`**: Validates all 25 schema, temporal span, word-count, citation, and continent registry rules (`0` failures required).
3. **`scripts/compile_okf_roads.py` (bootstrap pass)**: Regenerates the OKF v0.2 `wiki/` bundle and injects the updated `LINEAGE_*` arrays into `site/atlas.html`, skipping `dy > 160` checks only for unplaced new milestones.
4. **`site/build_tiles.py`**: Launches headless Chromium on `site/atlas.html`, exports `site/labels.json` and `site/atlas_data.js`, and renders the 5-level multi-scale raster pyramid (`site/tiles/0..4`).
5. **`scripts/compile_okf_roads.py --strict-coords`**: Re-verifies 100% milestone coverage, zero reversals, zero vertical spur slashes (`dy <= 160`), and zero OKF advisories against fresh `site/labels.json`.
6. **`site/check_layout.py` & `tests/sample_frames.py`**: Verifies all cartographic layout invariants and all 100 mobile viewport density frames (`100/100` pass rate required).
