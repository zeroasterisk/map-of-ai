#!/usr/bin/env python3
"""Playwright UX regression check (and optional screenshot capture) for Map of AI."""
from __future__ import annotations

import argparse
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"
SHOTS = SITE / "assets" / "screenshots"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args, **kwargs):
        pass


class ReusableHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def wait_map(page, url, ms=1200):
    page.goto(url, wait_until="networkidle")
    page.wait_for_function("() => window.__ATLAS && window.MAP")
    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
    page.wait_for_timeout(ms)


def expected_counts():
    lb = json.loads((SITE / "labels.json").read_text(encoding="utf-8"))
    ent = json.loads((SITE / "entities.json").read_text(encoding="utf-8"))
    prov_ev = sum(len(c.get("events", [])) for c in ent.get("countries", []))
    thread_ms = sum(len(t.get("milestones", [])) for t in ent.get("threads", []))
    island_ms = sum(len(i.get("events", [])) for i in lb.get("islands", []))
    roads = lb.get("roads", {})
    n_roads = len(roads.get("trunks", [])) + len(roads.get("branches", [])) + len(roads.get("spurs", []))
    return prov_ev + thread_ms + island_ms, n_roads, lb


def stub_analytics(page):
    page.route("**/*googletagmanager.com/**", lambda r: r.fulfill(status=200, content_type="application/javascript", body=""))
    page.route("**/*google-analytics.com/**", lambda r: r.fulfill(status=204, body=""))


def main():
    ap = argparse.ArgumentParser(description="Playwright UX verification for Map of AI")
    ap.add_argument("--capture-shots", action="store_true", help="Rewrite canonical screenshots under site/assets/screenshots/")
    args = ap.parse_args()

    total_ms, n_roads, lb = expected_counts()
    httpd = ReusableHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(SITE)))
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/index.html"
    failures = []
    console_errors = []
    page_errors = []

    # Static coordinate, monotonic-x, provenance, island-year, and synced-metadata checks
    ent_doc = json.loads((SITE / "entities.json").read_text(encoding="utf-8"))
    present = float(ent_doc["epoch"]["present"])
    year_end = int(ent_doc["epoch"]["year_end"])
    ev_by_id = {e["id"]: e for e in lb.get("events", [])}
    from collections import defaultdict
    by_prov = defaultdict(list)
    for e in lb.get("events", []):
        if float(e["year"]) >= present - 1.0:
            by_prov[e["country_id"]].append(e)
    for cid, pevs in sorted(by_prov.items()):
        pevs.sort(key=lambda e: (float(e["year"]), e["id"]))
        tol = 0.0 if cid == "closed-frontier-labs" else 6.0
        for a, b in zip(pevs, pevs[1:]):
            if float(b["year"]) > float(a["year"]) and float(b["x"]) < float(a["x"]) - tol:
                failures.append(
                    f"Monotonic-x violation in {cid}: {a['id']} ({a['year']}, x={a['x']}) -> "
                    f"{b['id']} ({b['year']}, x={b['x']}) exceeds tol={tol}"
                )
    for eid in ("google-tpu-v1-2016", "pytorch-2017"):
        ev = ev_by_id.get(eid)
        if not ev or ev.get("country_id") != "tooling-guild":
            failures.append(f"{eid} expected country_id=tooling-guild, got {ev.get('country_id') if ev else None!r}")
    isl_ev = {ev["id"]: ev for rk in lb.get("islands", []) for ev in rk.get("events", [])}
    if not isl_ev:
        failures.append("Expected at least 1 island milestone across ROCKS, got 0")
    for eid, ev in isl_ev.items():
        yr = float(ev.get("year", 0))
        if not (1900.0 <= yr <= present + 0.01):
            failures.append(f"Island event {eid} year={yr} out of valid range [1900, {present}]")
    for eid, want_yr in [("hinton-forward-forward-2022", 2022), ("autogpt-babyagi-loops-2023", 2023), ("prompt-incantation-lore-2023", 2023), ("capsule-networks-2017", 2017), ("dreyfus-alchemy-1965", 1965)]:
        ev = isl_ev.get(eid)
        if not ev:
            failures.append(f"Missing expected island event {eid}")
            continue
        got_yr = int(ev["year"])
        if got_yr != want_yr:
            failures.append(f"Island event {eid} year={got_yr}, expected {want_yr}")
    for rk in lb.get("islands", []):
        yrs = [float(ev["year"]) for ev in rk.get("events", [])]
        if yrs and not (min(yrs) - 0.5 <= float(rk["year"]) <= max(yrs) + 0.5):
            failures.append(f"Island anchor {rk['id']} year={rk['year']} outside [{min(yrs)-0.5}, {max(yrs)+0.5}]")
    idx_html = (SITE / "index.html").read_text(encoding="utf-8")
    n_cont = len(ent_doc["continents"])
    n_prov = len(ent_doc["countries"])
    n_spatial = sum(1 for c in ent_doc["countries"] if c.get("spatial"))
    n_isl = len(lb.get("islands", []))
    for snippet in (
        f"1666–{year_end}",
        f"{total_ms} primary-sourced milestones",
        f"{n_roads} audited lineage post roads",
        f'property="og:description" content="Explore 1666–{year_end} AI history across {n_cont} continents, {n_prov} provinces, {total_ms} primary-sourced milestones, and {n_roads} audited lineage post roads."',
        f'name="twitter:description" content="Explore 1666–{year_end} AI history across {n_cont} continents, {n_prov} provinces, {total_ms} primary-sourced milestones, and {n_roads} audited lineage post roads."',
        f"{n_cont} Continents · {n_prov} Provinces · {n_isl} Outlying Isles · {total_ms} Milestones",
    ):
        if snippet not in idx_html:
            failures.append(f"site/index.html missing synced metadata snippet: {snippet!r}")
    atlas_html = (SITE / "atlas.html").read_text(encoding="utf-8")
    atlas_snippet = f"Planimetric SVG plate — {n_cont} continents, {n_spatial} spatial provinces, and {n_isl} outlying islands (1666–{year_end})."
    if atlas_snippet not in atlas_html:
        failures.append(f"site/atlas.html missing synced banner snippet: {atlas_snippet!r}")

    def attach_error_listeners(pg, label: str):
        pg.on("pageerror", lambda e: page_errors.append(f"{label}: {e}"))
        pg.on("console", lambda m: console_errors.append(f"{label}: {m.text}") if m.type == "error" else None)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # 1. Desktop 1440x900
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            stub_analytics(page)
            attach_error_listeners(page, "1440")

            wait_map(page, base, 1400)
            tb = page.evaluate("""() => {
                const r = document.querySelector('.topbar').getBoundingClientRect();
                const conts = window.__ATLAS.worldItems.filter(it => it.id.startsWith('cont-')).map(it => ({
                    id: it.id, vis: it.visState
                }));
                const copyPos = document.querySelector('.copylink').getBoundingClientRect();
                return {
                    tbH: Math.round(r.height),
                    conts,
                    copyLeft: Math.round(copyPos.left),
                    copyTop: Math.round(copyPos.top),
                    brandSub: document.querySelector('#brand-sub')?.textContent || '',
                    aboutSum: document.querySelector('#about-summary')?.textContent || '',
                };
            }""")
            if tb["tbH"] > 44:
                failures.append(f"1440 topbar wrapped: height={tb['tbH']}")
            hidden_conts = [c["id"] for c in tb["conts"] if c["vis"] == 0]
            if hidden_conts:
                failures.append(f"Hidden continents at 1440 Alt 0: {hidden_conts}")
            if tb["copyLeft"] > 100 or tb["copyTop"] > 200:
                failures.append(f"Copy link not on topleft: left={tb['copyLeft']} top={tb['copyTop']}")
            if str(total_ms) not in tb["brandSub"] or str(total_ms) not in tb["aboutSum"] or str(n_roads) not in tb["aboutSum"]:
                failures.append(f"Dynamic counts mismatch (expected {total_ms}/{n_roads}): {tb['brandSub']!r}")
            print(f"1440x900: topbar={tb['tbH']}px, continents={len(tb['conts']) - len(hidden_conts)}/{len(tb['conts'])}, counts={total_ms}/{n_roads}")

            if args.capture_shots:
                page.screenshot(path=str(SHOTS / "map-of-ai-hero.png"))

            # About button preserves zoom
            page.evaluate("() => window.__ATLAS.smoothCameraTo(1505, 455, 3.8, 0)")
            page.wait_for_timeout(350)
            z_before = page.evaluate("() => window.MAP.getZoom()")
            page.click("#about-btn")
            page.wait_for_timeout(350)
            about_open = page.evaluate("() => document.querySelector('#about-backdrop').classList.contains('open')")
            z_after = page.evaluate("() => window.MAP.getZoom()")
            if not about_open or abs(z_after - z_before) > 0.05:
                failures.append(f"About button zoom bug: open={about_open}, {z_before} -> {z_after}")
            page.click("#about-close")
            page.wait_for_timeout(120)

            # HUD vs active .alt-btn across 9 zoom levels
            for tz in [0.0, 0.7, 0.85, 1.5, 2.5, 3.5, 3.6, 3.85, 4.5]:
                page.evaluate(f"() => window.__ATLAS.smoothCameraTo(1505, 455, {tz}, 0)")
                page.wait_for_timeout(60)
                st = page.evaluate("""() => ({
                    hud: document.querySelector('.hud').textContent,
                    acts: [...document.querySelectorAll('#alt-bar .alt-btn.active')].map(b => b.dataset.alt),
                })""")
                expected_alt = 0 if tz < 0.8 else 1 if tz < 2.0 else 2 if tz < 3.1 else 3 if tz < 3.8 else 4
                if f"Altitude {expected_alt} " not in st["hud"] or st["acts"] != [str(expected_alt)]:
                    failures.append(f"HUD/btn mismatch at z={tz}: expected={expected_alt}, got={st}")

            # Search & inspector checks
            for q in ["Gemini 4 Neon", "GPT-6.3 Astra", "AAIF Adds 4 Projects", "AGENTS.md", "Thomson Reuters v. ROSS"]:
                page.fill("#search-input", q)
                page.wait_for_timeout(70)
                if page.locator(".search-item").count() == 0:
                    failures.append(f"Search returned 0 results for {q!r}")

            page.fill("#search-input", "Gemini 4 Neon")
            page.wait_for_timeout(90)
            page.click(".search-item")
            page.wait_for_timeout(500)
            insp_text = page.evaluate("() => document.querySelector('#inspector').innerText")
            if "Gemini 4 Neon" not in insp_text or "West:" not in insp_text:
                failures.append("Gemini 4 Neon inspector missing lineage links")

            page.fill("#search-input", "PyTorch Released")
            page.wait_for_timeout(90)
            page.click(".search-item")
            page.wait_for_timeout(500)
            pt_text = page.evaluate("() => document.querySelector('#inspector').innerText")
            if "The Framework Harbour" not in pt_text:
                failures.append(f"PyTorch inspector expected The Framework Harbour, got: {pt_text[:180]!r}")

            page.fill("#search-input", "Rhine")
            page.wait_for_timeout(90)
            page.click(".search-item")
            page.wait_for_timeout(400)
            isl_href = page.evaluate("() => document.querySelector('#inspector a')?.href || ''")
            if not isl_href.startswith("http"):
                failures.append(f"Island-event missing clickable citation link: {isl_href!r}")
            page.evaluate("() => window.__closeInspector()")

            # Verify every mainland lod <= 3 milestone (including non-spatial tooling-guild) renders a town rosette
            p_atlas = ctx.new_page()
            p_atlas.set_viewport_size({"width": 1800, "height": 1050})
            attach_error_listeners(p_atlas, "atlas")
            p_atlas.goto(f"http://127.0.0.1:{port}/atlas.html?tilesrc=1&lod=3", wait_until="networkidle")
            p_atlas.wait_for_selector("#shapes .continent")
            p_atlas.wait_for_timeout(300)
            rosette_ids = set(p_atlas.evaluate(
                "() => [...document.querySelectorAll('#multi-scale-detail .detail-towns [data-event-id]')].map(el => el.getAttribute('data-event-id'))"
            ))
            expected_lod3 = {e["id"] for e in lb.get("events", []) if (e.get("lod") or 3) <= 3}
            missing_rosettes = sorted(expected_lod3 - rosette_ids)
            if missing_rosettes:
                failures.append(f"Missing lod=3 town rosettes for {len(missing_rosettes)} milestones: {missing_rosettes[:5]}")
            p_atlas.close()

            # Live jump from Alt 0 to Alt 3 without reload must not overlap the newly expanded HUD badge
            wait_map(page, base, 900)
            page.evaluate("() => window.__ATLAS.smoothCameraTo(1545, 470, 3.45, 0)")
            page.wait_for_timeout(200)
            overlap_js = """() => {
                const blocked = ['.hud', '.leaflet-top.leaflet-left']
                    .map(s => document.querySelector(s)?.getBoundingClientRect())
                    .filter(r => r && r.width > 0 && r.height > 0);
                const hits = [];
                for (const it of window.__ATLAS.worldItems) {
                    if (!it.visState || !it.stackEl) continue;
                    const r = it.stackEl.getBoundingClientRect();
                    if (r.width === 0 || r.height === 0) continue;
                    for (const b of blocked) {
                        if (r.left < b.right && r.right > b.left && r.top < b.bottom && r.bottom > b.top) {
                            hits.push({id: it.id, title: it.titleText});
                        }
                    }
                }
                return hits;
            }"""
            jump_overlaps = page.evaluate(overlap_js)
            if jump_overlaps:
                failures.append(f"Labels overlap expanded HUD immediately after Alt 0 -> Alt 3 jump: {jump_overlaps}")

            # Verify no visible label overlaps fixed .hud or .leaflet-top.leaflet-left on dense Alt 3 view
            wait_map(page, f"{base}?z=3.45&x=1545&y=470", 1200)
            overlaps = page.evaluate(overlap_js)
            if overlaps:
                failures.append(f"Labels overlap fixed HUD/controls at Alt 3: {overlaps}")
            # Also verify zero HUD/control overlaps at Alt 4 on the dense eastern frontier
            page.evaluate("() => window.__ATLAS.smoothCameraTo(1580, 440, 4.2, 0)")
            page.wait_for_timeout(200)
            overlaps_alt4 = page.evaluate(overlap_js)
            if overlaps_alt4:
                failures.append(f"Labels overlap fixed HUD/controls at Alt 4: {overlaps_alt4}")
            if args.capture_shots:
                wait_map(page, f"{base}?z=3.45&x=1545&y=470", 1200)
                page.screenshot(path=str(SHOTS / "map-of-ai-alt3.png"))

                ff = next((rk for rk in lb.get("islands", []) if rk["id"] == "forward-forward-swarm-cay"), None)
                fx, fy = (ff["cx"], ff["cy"]) if ff else (1377.8, 292.0)
                wait_map(page, f"{base}?z=3.2&x={fx}&y={fy}", 1200)
                page.screenshot(path=str(SHOTS / "map-of-ai-islands.png"))

                wait_map(page, f"{base}?z=4.4&x=1066.9&y=612.5", 1200)
                page.fill("#search-input", "OpenAI Founded")
                page.wait_for_timeout(120)
                if page.locator(".search-item").count() > 0:
                    page.click(".search-item")
                    page.wait_for_timeout(550)
                page.mouse.move(4, 4)
                page.evaluate("() => { const c = document.getElementById('card'); if (c) c.style.display = 'none'; }")
                page.wait_for_timeout(120)
                page.screenshot(path=str(SHOTS / "map-of-ai-lineage-roads.png"))
            ctx.close()

            if args.capture_shots:
                ctx_og = browser.new_context(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
                p_og = ctx_og.new_page()
                stub_analytics(p_og)
                wait_map(p_og, base, 1000)
                p_og.add_style_tag(content=".topbar, footer, .leaflet-control-container, .hud { display: none !important; }")
                p_og.evaluate("() => { window.MAP.invalidateSize({animate: false}); window.MAP.fitBounds([[-1050, 0], [0, 1800]], {animate: false}); window.__ATLAS.renderViewportLabels(); }")
                p_og.wait_for_timeout(800)
                p_og.screenshot(path=str(SHOTS / "map-of-ai-og.png"))
                ctx_og.close()

            # 2. Desktop 1280x800 topbar check + ?place= deep link
            ctx1280 = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
            p1280 = ctx1280.new_page()
            stub_analytics(p1280)
            attach_error_listeners(p1280, "1280")
            wait_map(p1280, f"{base}?place=deep-learning-basin", 1000)
            tb1280 = p1280.evaluate("() => ({h: Math.round(document.querySelector('.topbar').getBoundingClientRect().height), z: window.MAP.getZoom()})")
            if tb1280["h"] > 44:
                failures.append(f"1280 topbar wrapped: height={tb1280['h']}")
            if tb1280["z"] <= 0.1:
                failures.append(f"?place=deep-learning-basin did not zoom in: z={tb1280['z']}")
            ctx1280.close()

            # 3. Mobile 412x892 check
            ctx_m = browser.new_context(viewport={"width": 412, "height": 892}, device_scale_factor=2)
            p_m = ctx_m.new_page()
            stub_analytics(p_m)
            attach_error_listeners(p_m, "mobile")
            wait_map(p_m, base, 1100)
            mob = p_m.evaluate("""() => {
                const si = document.querySelector('#search-input').getBoundingClientRect();
                const ab = document.querySelector('#about-btn').getBoundingClientRect();
                const btns = [...document.querySelectorAll('#alt-bar .alt-btn')].map(b => Math.round(b.getBoundingClientRect().top));
                return {
                    searchVisible: si.width > 40 && si.height > 10,
                    aboutVisible: ab.width > 20 && ab.height > 10,
                    altRows: new Set(btns).size,
                    z: window.MAP.getZoom(),
                };
            }""")
            if not mob["searchVisible"] or not mob["aboutVisible"]:
                failures.append(f"Mobile Search/About not visible: {mob}")
            if mob["altRows"] != 1:
                failures.append(f"Mobile Alt buttons wrapped into {mob['altRows']} rows")
            if mob["z"] > -1.8:
                failures.append(f"Mobile did not zoom out to fit plate: z={mob['z']}")
            ctx_m.close()

            # 4. Offline file:// origin check (opaque "null" origin must still preserve citation links)
            ctx_f = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
            p_f = ctx_f.new_page()
            stub_analytics(p_f)
            attach_error_listeners(p_f, "file")
            wait_map(p_f, (SITE / "index.html").resolve().as_uri(), 800)
            p_f.fill("#search-input", "Rhine")
            p_f.wait_for_timeout(90)
            if p_f.locator(".search-item").count() > 0:
                p_f.click(".search-item")
                p_f.wait_for_timeout(350)
            f_info = p_f.evaluate("() => ({origin: window.location.origin, href: document.querySelector('#inspector a')?.href || ''})")
            if not f_info["href"].startswith("http"):
                failures.append(f"file:// origin stripped citation link (origin={f_info['origin']!r}): {f_info['href']!r}")
            ctx_f.close()

            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    if console_errors or page_errors:
        failures.append(f"Runtime errors: console={len(console_errors)} ({console_errors[:3]}) page={len(page_errors)} ({page_errors[:3]})")

    if failures:
        print("UX CHECK FAILED:")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("UX CHECK PASSED (0 failures, 0 console/page errors).")


if __name__ == "__main__":
    main()
