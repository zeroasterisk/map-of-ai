# `site/` — Static Atlas Plate & Viewer

Deployed to [mapofai.dev](https://mapofai.dev) by `.github/workflows/pages.yml` (which copies `wiki/` into `_site/wiki` and excludes `site/*.py`, `__pycache__/`, and this `README.md`).

For architecture, setup, and the full monthly refresh workflow, see [`../README.md`](../README.md) and [`../docs/REFRESH.md`](../docs/REFRESH.md).

## Key files

- `index.html` — Interactive Leaflet `L.CRS.Simple` 5-altitude viewer (loads pre-bundled `atlas_data.js` for both HTTP and offline `file://` opens, falling back to `tiles/meta.json`, `labels.json`, `anchors.json`, and `entities.json`).
- `atlas.html` — Generative planimetric SVG plate (`1800x1050` viewBox) used to render the raster tile pyramid (`?tilesrc=1&lod=z`) and export `labels.json`.
- `static-map.html` — Printable standalone static atlas view.
- `tiles/{0..4}/{x}/{y}.png` & `tiles/meta.json` — Multi-scale pure-terrain raster tile pyramid (7,599 PNGs, zero baked text).
- `.well-known/ai-catalog.json` — Machine-readable discovery manifest for the OKF v0.2 wiki, `entities.json`, and companion A2A agent card.
- `build_entities_json.py`, `build_registry_json.py`, `build_anchors.py`, `build_tiles.py`, `check_layout.py` — Local build and verification scripts (run via `scripts/refresh.py --build`; see [`../docs/REFRESH.md`](../docs/REFRESH.md)).
