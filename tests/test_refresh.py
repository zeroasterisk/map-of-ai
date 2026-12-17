#!/usr/bin/env python3
"""Unit tests for scripts/refresh.py YAML formatting, insertion, and leak-audit logic."""
from __future__ import annotations

import importlib.util
import io
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import yaml

REPO = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("refresh_mod", REPO / "scripts" / "refresh.py")
refresh = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(refresh)


class TestRefreshFormatting(unittest.TestCase):
    def test_format_flow_entry_round_trips_adversarial_inputs(self):
        cases = [
            ("yes", "https://example.org/a,b?x=1&y=2#frag[0]{k}", "Title: [1] & more"),
            ("no", "https://example.org/p(1),q(2)", "Line one\nline two"),
            ("null", "https://example.org/c}d{e", 'Quoted "word" and \\slash'),
            ("true", "https://example.org/simple", "Plain"),
            ("2027", "https://example.org/num", "Numeric name"),
            ("-leading-dash", "https://example.org/dash", "Dash name"),
            ("A: B, C", "https://example.org/colon:test", "Colon name"),
        ]
        for name, url, title in cases:
            args = types.SimpleNamespace(
                id="example-id-2027",
                name=name,
                year=2027.25,
                lod=3,
                one_line="Short summary with: colon, [brackets], and \"quotes\"",
                source_url=url,
                source_title=title,
            )
            line = refresh._format_flow_entry(args)
            self.assertEqual(line.count("\n"), 1, f"Entry must be single-line: {line!r}")
            parsed = yaml.safe_load(f"events:\n{line}")["events"]
            self.assertEqual(len(parsed), 1)
            ev = parsed[0]
            self.assertEqual(set(ev.keys()), {"id", "name", "year", "lod", "one_line", "sources"})
            self.assertIsInstance(ev["name"], str)
            self.assertEqual(ev["name"], name)
            self.assertEqual(ev["sources"], [{"url": url, "title": title}])
            self.assertEqual(set(ev["sources"][0].keys()), {"url", "title"})

    def test_insert_flow_line_preserves_comments_and_order(self):
        sample = (
            "# Header comment\n"
            "countries:\n"
            "  alpha:\n"
            "    events:\n"
            '      - {id: first-2025, name: "First", year: 2025.1, lod: 3, one_line: "One", sources: [{url: "https://example.org/1", title: "1"}]}\n'
            '      - {id: third-2026, name: "Third", year: 2026.5, lod: 3, one_line: "Three", sources: [{url: "https://example.org/3", title: "3"}]}\n'
            "  beta:\n"
            "    events:\n"
            '      - {id: other-2026, name: "Other", year: 2026.0, lod: 4, one_line: "Other", sources: [{url: "https://example.org/o", title: "o"}]}\n'
        )
        args = types.SimpleNamespace(
            id="second-2026",
            name="Second",
            year=2026.1,
            lod=3,
            one_line="Two",
            source_url="https://example.org/2",
            source_title="2",
        )
        updated = refresh._insert_flow_line(sample, "alpha", 2026.1, "second-2026", refresh._format_flow_entry(args))
        self.assertTrue(updated.startswith("# Header comment\n"))
        ids = [e["id"] for e in yaml.safe_load(updated)["countries"]["alpha"]["events"]]
        self.assertEqual(ids, ["first-2025", "second-2026", "third-2026"])


class TestRefreshLeakAudit(unittest.TestCase):
    def test_extra_patterns_scan_self_and_binary_excluded_from_count(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "scripts").mkdir()
            self_file = root / "scripts" / "refresh.py"
            self_file.write_text("SECRET_SELF_MARKER = 1\n", encoding="utf-8")
            (root / "clean.txt").write_text("hello world\n", encoding="utf-8")
            (root / "binary.bin").write_bytes(b"\xff\xfe\x00\x01")
            extra = root / "extra.txt"
            extra.write_text("SECRET_SELF_MARKER\n", encoding="utf-8")
            with mock.patch.object(refresh, "ROOT", root), mock.patch.object(refresh, "__file__", str(self_file)):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    with self.assertRaises(SystemExit) as ctx:
                        refresh.cmd_audit_leaks(str(extra))
                self.assertEqual(ctx.exception.code, 1)
                out = buf.getvalue()
                # Only 2 UTF-8 text files (refresh.py, clean.txt; extra.txt is outside in real use, counted here = 3)
                self.assertIn("scanned=3 text files", out)
                self.assertIn("skipped_undecodable=1", out)
                self.assertIn("scripts/refresh.py:1", out)

    def test_home_path_regex_ignores_http_urls_and_catches_local_paths(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "url.txt").write_text(
                "See https://example.org/~ctm/ho" + "me/text/paper.pdf and http://example.org/Us" + "ers/guide/ and /users/alice/repos\n",
                encoding="utf-8",
            )
            with mock.patch.object(refresh, "ROOT", root), mock.patch.object(refresh, "__file__", str(root / "scripts/refresh.py")):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    refresh.cmd_audit_leaks(None)
                self.assertIn("hits=0", buf.getvalue())
        hp = "/ho" + "me/alice/repo"
        up = "/Us" + "ers/bob/repo"
        lp = "/usr/local/acme/ho" + "me/bob/repo"
        samples = [
            f'path = "{hp}"\n',
            f"inline `{hp}` span\n",
            f"uri file://{hp}\n",
            f"<code>{hp}</code>\n",
            f"csv,{hp},tail\n",
            f"{{{hp}}}\n",
            f"pipe|{hp}|\n",
            f"line1\n{hp}\n",
            f"inline `{up}` span\n",
            f"inline `{lp}` span\n",
            f"uri file://{lp}\n",
            f"fedora `/var{hp}`\n",
            f"solaris `/export{hp}`\n",
            f"mount `/mnt/data{hp}`\n",
        ]
        for text in samples:
            with self.subTest(sample=text.strip()), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                (root / "leak.md").write_text(text, encoding="utf-8")
                with mock.patch.object(refresh, "ROOT", root), mock.patch.object(refresh, "__file__", str(root / "scripts/refresh.py")):
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        with self.assertRaises(SystemExit) as ctx:
                            refresh.cmd_audit_leaks(None)
                    self.assertEqual(ctx.exception.code, 1)
                    self.assertIn("hits=1", buf.getvalue())

    def test_crossref_url_does_not_double_encode_doi(self):
        u = "https://doi.org/10.1016/S0169-7552%2898%2900110-X"
        got = refresh._crossref_url(u)
        self.assertEqual(got, "https://api.crossref.org/works/10.1016/S0169-7552%2898%2900110-X")
        self.assertNotIn("%25", got)
        self.assertEqual(
            refresh._crossref_url("https://dl.acm.org/doi/10.1145/122344.122377"),
            "https://api.crossref.org/works/10.1145/122344.122377",
        )
        self.assertEqual(
            refresh._crossref_url("https://www.nature.com/articles/s41586-024-07487-w"),
            "https://api.crossref.org/works/10.1038/s41586-024-07487-w",
        )

    def test_epoch_validation_rejects_invalid_and_mismatched_dates(self):
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "epoch.json"
            with mock.patch.object(refresh, "EPOCH_PATH", ep):
                with self.assertRaises(SystemExit):
                    refresh.cmd_set_epoch(2027.1, "2027-13-45", "Bad Date")
                with self.assertRaises(SystemExit):
                    refresh.cmd_set_epoch(2026.08, "2027-01-31", "Mismatch")
                with self.assertRaises(SystemExit):
                    refresh.load_epoch()
                ep.write_text('{"present": NaN, "as_of": "2026-12-17", "label": "Dec", "year_end": 2026}', encoding="utf-8")
                with self.assertRaises(SystemExit):
                    refresh.load_epoch()
                ep.write_text('{"present": 2026.96, "as_of": "2027-02-30", "label": "Bad", "year_end": 2027}', encoding="utf-8")
                with mock.patch.object(refresh.subprocess, "run") as mock_run:
                    with self.assertRaises(SystemExit):
                        refresh.cmd_build()
                    mock_run.assert_not_called()

    def test_format_flow_entry_preserves_three_decimal_year(self):
        args = types.SimpleNamespace(
            id="precise-2026",
            name="Precise",
            year=2026.955,
            lod=4,
            one_line="Exact decimal year",
            source_url="https://example.org/p",
            source_title="P",
        )
        line = refresh._format_flow_entry(args)
        ev = yaml.safe_load(f"events:\n{line}")["events"][0]
        self.assertEqual(ev["year"], 2026.955)
        self.assertEqual(ev["lod"], 4)

    def test_mode_flags_are_mutually_exclusive(self):
        parser = refresh.build_parser()
        with mock.patch("sys.stderr", io.StringIO()):
            with self.assertRaises(SystemExit):
                parser.parse_args(["--status", "--build"])

    def test_sync_site_metadata_fails_on_unmatched_template(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            site = root / "site"
            site.mkdir()
            (site / "index.html").write_text("<html>rewritten meta</html>", encoding="utf-8")
            (site / "atlas.html").write_text("<html>atlas</html>", encoding="utf-8")
            (site / "labels.json").write_text('{"islands":[],"roads":{"trunks":[],"branches":[],"spurs":[]}}', encoding="utf-8")
            (site / "entities.json").write_text('{"continents":[],"countries":[],"threads":[]}', encoding="utf-8")
            ep = root / "epoch.json"
            ep.write_text('{"present":2026.96,"as_of":"2026-12-17","label":"December 2026","year_end":2026}', encoding="utf-8")
            with mock.patch.object(refresh, "SITE_DIR", site), mock.patch.object(refresh, "EPOCH_PATH", ep):
                with self.assertRaises(SystemExit):
                    refresh.sync_site_metadata()

    def test_sync_ai_catalog_skips_agent_entry_by_default(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            site = root / "site"
            (site / ".well-known").mkdir(parents=True)
            cat_path = site / ".well-known" / "ai-catalog.json"
            cat_path.write_text(json.dumps({"entries": [
                {"identifier": "urn:air:mapofai.dev:agents:cartographer", "description": "query the 517-milestone catalog", "updatedAt": "2026-10-15T00:00:00Z"},
                {"identifier": "urn:air:mapofai.dev:knowledge:okf-llm-wiki", "description": "old", "updatedAt": "2026-10-15T00:00:00Z"},
            ]}), encoding="utf-8")
            (site / "labels.json").write_text('{"islands":[],"roads":{"trunks":[],"branches":[],"spurs":[]}}', encoding="utf-8")
            (site / "entities.json").write_text('{"continents":[],"countries":[],"threads":[]}', encoding="utf-8")
            ep = root / "epoch.json"
            ep.write_text('{"present":2026.96,"as_of":"2026-12-17","label":"December 2026","year_end":2026}', encoding="utf-8")
            with mock.patch.object(refresh, "ROOT", root), mock.patch.object(refresh, "SITE_DIR", site), mock.patch.object(refresh, "WIKI_DIR", root / "wiki"), mock.patch.object(refresh, "AI_CATALOG_PATH", cat_path), mock.patch.object(refresh, "EPOCH_PATH", ep):
                with redirect_stdout(io.StringIO()):
                    refresh.sync_ai_catalog(sync_agent=False)
                out = json.loads(cat_path.read_text(encoding="utf-8"))
                self.assertEqual(out["entries"][0]["updatedAt"], "2026-10-15T00:00:00Z")
                self.assertIn("517-milestone", out["entries"][0]["description"])
                self.assertEqual(out["entries"][1]["updatedAt"], "2026-12-17T00:00:00Z")
                with redirect_stdout(io.StringIO()):
                    refresh.sync_ai_catalog(sync_agent=True)
                out2 = json.loads(cat_path.read_text(encoding="utf-8"))
                self.assertEqual(out2["entries"][0]["updatedAt"], "2026-12-17T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
