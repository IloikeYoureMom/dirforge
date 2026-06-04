"""Unit tests for DirForge's multi-format export (JSON, CSV, XML)."""

import os
import json
import csv
import shutil
import tempfile
import xml.etree.ElementTree as ET
import unittest

import sys
sys.path.insert(0, "dirforge")

from dirforge.exporters import (
    generate_export,
    export_json,
    export_csv,
    export_xml,
    _format_size,
    _result_to_dict,
    _build_status_breakdown,
)
from dirforge.scanner import ScanResult


def _make_results() -> list:
    """Create a standard set of test ScanResults."""
    return [
        ScanResult(
            url="http://example.com/admin",
            path="admin/",
            status_code=200,
            content_length=512,
            content_type="text/html",
            title="Admin Dashboard",
            server="nginx",
            interesting=True,
            response_time=0.123,
        ),
        ScanResult(
            url="http://example.com/.env",
            path=".env",
            status_code=403,
            content_length=0,
            content_type="",
            title="",
            server="",
            interesting=True,
            response_time=0.045,
        ),
        ScanResult(
            url="http://example.com/api/users",
            path="api/users",
            status_code=200,
            content_length=2048,
            content_type="application/json",
            title="Users API",
            server="Apache",
            response_time=0.234,
        ),
        ScanResult(
            url="http://example.com/backup",
            path="backup/",
            status_code=301,
            content_length=0,
            content_type="",
            is_redirect=True,
            redirect_url="http://example.com/backup/",
            server="",
            response_time=0.067,
        ),
    ]


class TestFormatSize(unittest.TestCase):
    """Tests for the _format_size helper."""

    def test_zero_bytes(self):
        self.assertEqual(_format_size(0), "0 B")

    def test_bytes(self):
        self.assertEqual(_format_size(500), "500 B")

    def test_kilobytes(self):
        self.assertEqual(_format_size(2048), "2.0 KB")

    def test_megabytes(self):
        self.assertEqual(_format_size(5 * 1024 * 1024), "5.0 MB")


class TestBuildStatusBreakdown(unittest.TestCase):
    """Tests for _build_status_breakdown helper."""

    def test_counts_correctly(self):
        results = [
            ScanResult(url="http://x.com/a", path="a", status_code=200, content_length=0, content_type=""),
            ScanResult(url="http://x.com/b", path="b", status_code=200, content_length=0, content_type=""),
            ScanResult(url="http://x.com/c", path="c", status_code=403, content_length=0, content_type=""),
        ]
        breakdown = _build_status_breakdown(results)
        self.assertEqual(breakdown, {200: 2, 403: 1})

    def test_empty_results(self):
        self.assertEqual(_build_status_breakdown([]), {})


class TestResultToDict(unittest.TestCase):
    """Tests for _result_to_dict helper."""

    def test_all_fields_present(self):
        r = _make_results()[0]
        d = _result_to_dict(r, "http://example.com")
        self.assertEqual(d["url"], "http://example.com/admin")
        self.assertEqual(d["path"], "admin/")
        self.assertEqual(d["status_code"], 200)
        self.assertEqual(d["content_length"], 512)
        self.assertEqual(d["content_length_display"], "512 B")
        self.assertEqual(d["content_type"], "text/html")
        self.assertEqual(d["title"], "Admin Dashboard")
        self.assertEqual(d["server"], "nginx")
        self.assertEqual(d["is_redirect"], False)
        self.assertEqual(d["interesting"], True)


class TestExportJson(unittest.TestCase):
    """Tests for JSON export format."""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
        self.path = self.tmp.name
        self.tmp.close()

    def tearDown(self):
        os.unlink(self.path)

    def test_export_json_valid_structure(self):
        results = _make_results()
        export_json(results, "http://example.com", 100, 12.5, self.path, errors_count=2, retries=3)

        with open(self.path) as f:
            data = json.load(f)

        # Top-level keys
        self.assertIn("metadata", data)
        self.assertIn("results", data)
        self.assertIn("status_breakdown", data)

        # Metadata
        meta = data["metadata"]
        self.assertEqual(meta["tool"], "DirForge")
        self.assertEqual(meta["target"], "http://example.com")
        self.assertEqual(meta["total_scanned"], 100)
        self.assertEqual(meta["total_found"], 4)
        self.assertEqual(meta["duration_seconds"], 12.5)
        self.assertEqual(meta["errors"], 2)
        self.assertEqual(meta["retries"], 3)
        self.assertIn("generated_at", meta)

        # Results
        self.assertEqual(len(data["results"]), 4)
        self.assertEqual(data["results"][0]["path"], "admin/")
        self.assertEqual(data["results"][0]["status_code"], 200)
        self.assertEqual(data["results"][0]["interesting"], True)
        self.assertEqual(data["results"][1]["path"], ".env")
        self.assertEqual(data["results"][1]["status_code"], 403)
        self.assertEqual(data["results"][2]["path"], "api/users")

        # Status breakdown
        self.assertEqual(data["status_breakdown"], {"200": 2, "301": 1, "403": 1})

    def test_export_json_empty_results(self):
        export_json([], "http://example.com", 0, 0.0, self.path)

        with open(self.path) as f:
            data = json.load(f)

        self.assertEqual(data["metadata"]["total_found"], 0)
        self.assertEqual(data["results"], [])
        self.assertEqual(data["status_breakdown"], {})

    def test_export_json_well_formed(self):
        """Verify JSON is syntactically valid and prettified."""
        results = _make_results()
        export_json(results, "http://example.com", 50, 5.0, self.path)

        with open(self.path) as f:
            content = f.read()

        # Should be prettified with indentation
        parsed = json.loads(content)
        self.assertIn('"metadata"', content)
        self.assertIn('  ', content)  # indentation
        self.assertEqual(parsed["metadata"]["total_scanned"], 50)


class TestExportCsv(unittest.TestCase):
    """Tests for CSV export format."""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
        self.path = self.tmp.name
        self.tmp.close()

    def tearDown(self):
        os.unlink(self.path)

    def _read_csv_lines(self) -> list[list[str]]:
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            return list(reader)

    def test_export_csv_metadata_header(self):
        results = _make_results()
        export_csv(results, "http://example.com", 100, 12.5, self.path, errors_count=2, retries=3)

        lines = self._read_csv_lines()
        # First rows are metadata comments
        self.assertEqual(lines[0][0], "#")
        self.assertEqual(lines[0][1], "DirForge Scan Report")
        self.assertIn("http://example.com", lines[3][2])

    def test_export_csv_column_headers(self):
        results = _make_results()
        export_csv(results, "http://example.com", 100, 12.5, self.path)

        lines = self._read_csv_lines()
        # Find the column header row (after the blank line)
        headers = None
        for line in lines:
            if line and line[0] == "url":
                headers = line
                break

        self.assertIsNotNone(headers)
        self.assertIn("path", headers)
        self.assertIn("status_code", headers)
        self.assertIn("content_length", headers)
        self.assertIn("title", headers)
        self.assertIn("interesting", headers)

    def test_export_csv_data_rows(self):
        results = _make_results()
        export_csv(results, "http://example.com", 100, 12.5, self.path)

        lines = self._read_csv_lines()
        # Find data rows (after the header row)
        data_rows = [line for line in lines if line and line[0].startswith("http")]

        self.assertEqual(len(data_rows), 4)
        self.assertIn("admin/", data_rows[0])
        self.assertEqual(data_rows[0][2], "200")
        self.assertEqual(data_rows[0][11], "True")  # interesting column
        self.assertIn(".env", data_rows[1])
        self.assertEqual(data_rows[1][2], "403")

    def test_export_csv_empty_results(self):
        export_csv([], "http://example.com", 0, 0.0, self.path)

        lines = self._read_csv_lines()
        data_rows = [line for line in lines if line and line[0].startswith("http")]
        self.assertEqual(len(data_rows), 0)

    def test_export_csv_retries_in_metadata(self):
        results = _make_results()
        export_csv(results, "http://example.com", 100, 12.5, self.path, retries=5)

        content = open(self.path, encoding="utf-8").read()
        self.assertIn("Retries: 5", content)

    def test_export_csv_boolean_values(self):
        """Verify boolean fields are rendered as 'True'/'False' strings."""
        results = _make_results()
        export_csv(results, "http://example.com", 100, 12.5, self.path)

        content = open(self.path, encoding="utf-8").read()
        self.assertIn(",True,", content)
        self.assertIn(",False,", content)

    def test_export_csv_quoting_special_chars(self):
        """CSV should properly quote fields containing commas, newlines, and quotes."""
        results = [
            ScanResult(
                url="http://example.com/path,with,commas",
                path="path,with,commas",
                status_code=200,
                content_length=100,
                content_type="text/html",
                title="Title, with, commas",
                server="nginx",
            ),
            ScanResult(
                url="http://example.com/multiline",
                path="multi\nline/path",
                status_code=403,
                content_length=50,
                content_type="text/plain",
                title="Line1\nLine2\nLine3",
            ),
            ScanResult(
                url='http://example.com/with"quotes"',
                path='path/with"quotes"',
                status_code=301,
                content_length=0,
                content_type="",
                title='Say "Hello, World!"',
                is_redirect=True,
                redirect_url='http://example.com/"redirected"',
            ),
        ]
        export_csv(results, "http://example.com", 3, 0.5, self.path)

        # Read back with csv.reader (handles all quoting correctly)
        lines = self._read_csv_lines()
        # Find data rows (skip metadata header + blank + column header)
        data_rows = [l for l in lines if l and l[0].startswith("http")]
        self.assertEqual(len(data_rows), 3)

        # Row 1: commas in path, title, url
        r0 = data_rows[0]
        self.assertEqual(r0[0], "http://example.com/path,with,commas")
        self.assertEqual(r0[1], "path,with,commas")
        self.assertEqual(r0[6], "Title, with, commas")  # title column

        # Row 2: newlines in path and title
        r1 = data_rows[1]
        self.assertEqual(r1[1], "multi\nline/path")
        self.assertEqual(r1[6], "Line1\nLine2\nLine3")
        self.assertEqual(r1[2], "403")

        # Row 3: double quotes in path, title, url, redirect_url
        r2 = data_rows[2]
        self.assertEqual(r2[0], 'http://example.com/with"quotes"')
        self.assertEqual(r2[1], 'path/with"quotes"')
        self.assertEqual(r2[6], 'Say "Hello, World!"')
        self.assertEqual(r2[9], 'http://example.com/"redirected"')  # redirect_url column

        # Verify raw CSV contains proper quoting
        with open(self.path, encoding="utf-8") as f:
            raw = f.read()

        # Expect quoted fields for comma-containing values
        self.assertIn('"path,with,commas"', raw)
        self.assertIn('"Title, with, commas"', raw)
        # Double quotes in CSV are escaped as ""
        self.assertIn('""quotes""', raw)
        # Newlines in quoted fields
        self.assertIn('"Line1\nLine2\nLine3"', raw)


class TestExportXml(unittest.TestCase):
    """Tests for XML export format."""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".xml", delete=False)
        self.path = self.tmp.name
        self.tmp.close()

    def tearDown(self):
        os.unlink(self.path)

    def test_export_xml_valid_structure(self):
        results = _make_results()
        export_xml(results, "http://example.com", 100, 12.5, self.path, errors_count=2, retries=3)

        tree = ET.parse(self.path)
        root = tree.getroot()

        self.assertEqual(root.tag, "dirforge_scan")
        self.assertEqual(root.attrib["target"], "http://example.com")
        self.assertEqual(root.attrib["version"], "1.1.0")

        # Metadata
        meta = root.find("metadata")
        self.assertIsNotNone(meta)
        self.assertEqual(meta.find("total_scanned").text, "100")
        self.assertEqual(meta.find("total_found").text, "4")
        self.assertEqual(meta.find("duration_seconds").text, "12.50")
        self.assertEqual(meta.find("errors").text, "2")
        self.assertEqual(meta.find("retries").text, "3")
        self.assertEqual(meta.find("interesting_count").text, "2")

        # Status breakdown
        statuses = meta.find("status_breakdown").findall("status")
        status_map = {s.attrib["code"]: s.attrib["count"] for s in statuses}
        self.assertEqual(status_map, {"200": "2", "301": "1", "403": "1"})

        # Results
        results_elem = root.find("results")
        self.assertIsNotNone(results_elem)
        self.assertEqual(results_elem.attrib["count"], "4")

        result_elems = results_elem.findall("result")
        self.assertEqual(len(result_elems), 4)

        # First result
        r0 = result_elems[0]
        self.assertEqual(r0.attrib["interesting"], "true")
        self.assertEqual(r0.attrib["depth"], "0")
        self.assertEqual(r0.find("path").text, "admin/")
        self.assertEqual(r0.find("status_code").text, "200")
        self.assertEqual(r0.find("title").text, "Admin Dashboard")
        self.assertEqual(r0.find("server").text, "nginx")

        # Second result (redirect)
        r3 = result_elems[3]
        self.assertEqual(r3.find("path").text, "backup/")
        self.assertEqual(r3.find("status_code").text, "301")
        self.assertEqual(r3.find("is_redirect").text, "true")
        self.assertEqual(r3.find("redirect_url").text, "http://example.com/backup/")

    def test_export_xml_special_chars_escaped(self):
        """XML special characters must be properly escaped."""
        results = [
            ScanResult(
                url="http://x.com/a&b?q=1<2>3",
                path="a&b",
                status_code=200,
                content_length=10,
                content_type="text/html",
                title='Title with "quotes" & <angle>',
            ),
        ]
        export_xml(results, "http://example.com", 10, 1.0, self.path)

        content = open(self.path, encoding="utf-8").read()
        self.assertIn("&amp;", content)
        self.assertIn("&lt;", content)
        self.assertIn("&gt;", content)
        # Note: " in element body is valid XML without escaping,
        # only XML attributes require &quot;. So we don't check for &quot; here.

        # Should still parse as valid XML with correct decoded values
        tree = ET.parse(self.path)
        r = tree.getroot().find("results/result")
        self.assertEqual(r.find("title").text, 'Title with "quotes" & <angle>')

    def test_export_xml_empty_results(self):
        export_xml([], "http://example.com", 0, 0.0, self.path)

        tree = ET.parse(self.path)
        root = tree.getroot()
        self.assertEqual(root.find("metadata/total_found").text, "0")
        self.assertEqual(root.find("results").attrib["count"], "0")
        self.assertEqual(len(root.find("results").findall("result")), 0)

    def test_export_xml_interesting_flag(self):
        results = _make_results()
        export_xml(results, "http://example.com", 10, 1.0, self.path)

        tree = ET.parse(self.path)
        result_elems = tree.getroot().find("results").findall("result")

        # First two results are interesting
        self.assertEqual(result_elems[0].attrib["interesting"], "true")
        self.assertEqual(result_elems[1].attrib["interesting"], "true")
        # Last two are not
        self.assertEqual(result_elems[2].attrib["interesting"], "false")
        self.assertEqual(result_elems[3].attrib["interesting"], "false")

    def test_export_xml_xml_declaration(self):
        export_xml([], "http://example.com", 0, 0.0, self.path)
        content = open(self.path, encoding="utf-8").read()
        self.assertTrue(content.startswith('<?xml version="1.0" encoding="UTF-8"?>'))


class TestGenerateExportDispatcher(unittest.TestCase):
    """Tests for the generate_export dispatcher routing."""

    def setUp(self):
        self.results = _make_results()

    def _export_to_tmp(self, ext: str) -> str:
        tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
        path = tmp.name
        tmp.close()
        generate_export(self.results, "http://example.com", 10, 1.0, path,
                        errors_count=0, retries=0)
        return path

    def test_dispatcher_json(self):
        path = self._export_to_tmp(".json")
        try:
            with open(path) as f:
                json.load(f)  # Should not raise
        finally:
            os.unlink(path)

    def test_dispatcher_csv(self):
        path = self._export_to_tmp(".csv")
        try:
            with open(path, newline="", encoding="utf-8") as f:
                list(csv.reader(f))  # Should not raise
        finally:
            os.unlink(path)

    def test_dispatcher_xml(self):
        path = self._export_to_tmp(".xml")
        try:
            ET.parse(path)  # Should not raise
        finally:
            os.unlink(path)

    def test_dispatcher_unknown_extension_fallback_to_json(self):
        """An unrecognized extension should fall back to JSON format."""
        path = self._export_to_tmp(".unknown")
        try:
            with open(path) as f:
                data = json.load(f)
            self.assertIn("metadata", data)
        finally:
            os.unlink(path)

    def test_dispatcher_no_extension_fallback_to_json(self):
        path = self._export_to_tmp("")  # No extension
        try:
            with open(path) as f:
                data = json.load(f)
            self.assertIn("results", data)
        finally:
            os.unlink(path)


class TestExportWithEdgeCases(unittest.TestCase):
    """Edge case tests across all formats."""

    def test_all_formats_with_empty_results(self):
        """All three formats should handle empty results gracefully."""
        for ext in [".json", ".csv", ".xml"]:
            tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
            path = tmp.name
            tmp.close()
            try:
                generate_export([], "http://example.com", 0, 0.0, path)
                with open(path) as f:
                    content = f.read()
                self.assertGreater(len(content), 0, f"{ext} produced empty output")
            finally:
                os.unlink(path)

    def test_all_formats_with_single_result(self):
        """All formats should handle exactly one result."""
        results = [
            ScanResult(url="http://example.com/test", path="test", status_code=200,
                       content_length=100, content_type="text/plain"),
        ]
        for ext in [".json", ".csv", ".xml"]:
            tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
            path = tmp.name
            tmp.close()
            try:
                generate_export(results, "http://example.com", 1, 0.5, path)
                with open(path) as f:
                    content = f.read()
                self.assertIn("test", content)
            finally:
                os.unlink(path)

    def test_all_formats_with_retries_and_errors(self):
        """Retry and error counts should appear in all formats."""
        results = _make_results()
        for ext in [".json", ".csv", ".xml"]:
            tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
            path = tmp.name
            tmp.close()
            try:
                generate_export(results, "http://example.com", 100, 5.0, path,
                                errors_count=3, retries=7)
                # Parse the structured export to check fields precisely
                if ext == ".json":
                    with open(path) as f:
                        data = json.load(f)
                    self.assertEqual(data["metadata"]["retries"], 7)
                    self.assertEqual(data["metadata"]["errors"], 3)
                elif ext == ".csv":
                    with open(path, encoding="utf-8") as f:
                        text = f.read()
                    self.assertIn("Retries: 7", text)
                    self.assertIn("Errors: 3", text)
                elif ext == ".xml":
                    tree = ET.parse(path)
                    root = tree.getroot()
                    self.assertEqual(root.find("metadata/retries").text, "7")
                    self.assertEqual(root.find("metadata/errors").text, "3")
            finally:
                os.unlink(path)


class TestUnicodeEncodingCrossFormat(unittest.TestCase):
    """Tests that unicode and emoji characters survive roundtrips in all formats."""

    _unicode_results = [
        ScanResult(
            url="http://café.example.com/menú",
            path="menú/ítem",
            status_code=200,
            content_length=100,
            content_type="text/html; charset=utf-8",
            title="Café à la crème — 日本語 中文 рyccкий",
            server="nginx/1.24",
            interesting=True,
        ),
        ScanResult(
            url="http://emoji.test//",
            path="/",
            status_code=200,
            content_length=256,
            content_type="text/html",
            title=" DirForge Scan   — 3⃣2⃣1⃣ Go!",
            server="emoji-server",
            interesting=True,
        ),
        ScanResult(
            url="http://rtl.example.com/שלום/العربية",
            path="שלום/العربية/مرحبا",
            status_code=403,
            content_length=0,
            content_type="",
            title="مرحبا بالعالم — שלום עולם",
        ),
    ]

    def setUp(self):
        self._tmpdir = tempfile.mkdtemp()
        self.path = os.path.join(self._tmpdir, "export")

    def tearDown(self):
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    # ── JSON unicode ──────────────────────────────────────────────────

    def test_json_unicode_roundtrip(self):
        """JSON should preserve unicode/emoji characters through roundtrip."""
        self.path += ".json"
        export_json(self._unicode_results, "http://café.example.com", 3, 1.5,
                    self.path, errors_count=0, retries=1)

        with open(self.path, encoding="utf-8") as f:
            raw = f.read()

        # Raw JSON should contain actual unicode chars (not \u escapes)
        self.assertIn("Café", raw)
        self.assertIn("日本語", raw)
        self.assertIn("", raw)
        self.assertIn("", raw)
        self.assertIn("שלום", raw)
        self.assertIn("العربية", raw)

        # Parse and verify structured roundtrip
        data = json.loads(raw)
        r0 = data["results"][0]
        self.assertEqual(r0["path"], "menú/ítem")
        self.assertEqual(r0["title"], "Café à la crème — 日本語 中文 рyccкий")

        r1 = data["results"][1]
        self.assertEqual(r1["path"], "/")
        self.assertEqual(r1["title"], " DirForge Scan   — 3⃣2⃣1⃣ Go!")
        self.assertEqual(r1["server"], "emoji-server")

        r2 = data["results"][2]
        self.assertEqual(r2["path"], "שלום/العربية/مرحبا")
        self.assertEqual(r2["title"], "مرحبا بالعالم — שלום עולם")

    # ── CSV unicode ───────────────────────────────────────────────────

    def test_csv_unicode_roundtrip(self):
        """CSV should preserve unicode/emoji characters through roundtrip."""
        self.path += ".csv"
        export_csv(self._unicode_results, "http://café.example.com", 3, 1.5,
                   self.path, errors_count=0, retries=1)

        with open(self.path, encoding="utf-8") as f:
            raw = f.read()

        # Raw CSV should contain actual unicode chars
        self.assertIn("Café", raw)
        self.assertIn("", raw)
        self.assertIn("", raw)
        self.assertIn("שלום", raw)

        # Parse and verify structured roundtrip
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            rows = list(reader)

        data_rows = [r for r in rows if r and r[0].startswith("http")]
        self.assertEqual(len(data_rows), 3)

        self.assertEqual(data_rows[0][1], "menú/ítem")
        self.assertEqual(data_rows[0][6], "Café à la crème — 日本語 中文 рyccкий")

        self.assertEqual(data_rows[1][1], "/")
        self.assertEqual(data_rows[1][6], " DirForge Scan   — 3⃣2⃣1⃣ Go!")
        self.assertEqual(data_rows[1][7], "emoji-server")

        self.assertEqual(data_rows[2][1], "שלום/العربية/مرحبا")
        self.assertEqual(data_rows[2][6], "مرحبا بالعالم — שלום עולם")

    # ── XML unicode ───────────────────────────────────────────────────

    def test_xml_unicode_roundtrip(self):
        """XML should preserve unicode/emoji characters through roundtrip."""
        self.path += ".xml"
        export_xml(self._unicode_results, "http://café.example.com", 3, 1.5,
                   self.path, errors_count=0, retries=1)

        with open(self.path, encoding="utf-8") as f:
            raw = f.read()

        # Raw XML should contain actual unicode chars
        self.assertIn("Café", raw)
        self.assertIn("", raw)
        self.assertIn("", raw)
        self.assertIn("שלום", raw)

        # Parse and verify structured roundtrip
        tree = ET.parse(self.path)
        root = tree.getroot()
        result_elems = root.find("results").findall("result")
        self.assertEqual(len(result_elems), 3)

        self.assertEqual(result_elems[0].find("path").text, "menú/ítem")
        self.assertEqual(result_elems[0].find("title").text, "Café à la crème — 日本語 中文 рyccкий")

        self.assertEqual(result_elems[1].find("path").text, "/")
        self.assertEqual(result_elems[1].find("title").text, " DirForge Scan   — 3⃣2⃣1⃣ Go!")
        self.assertEqual(result_elems[1].find("server").text, "emoji-server")

        self.assertEqual(result_elems[2].find("path").text, "שלום/العربية/مرحبا")
        self.assertEqual(result_elems[2].find("title").text, "مرحبا بالعالم — שלום עולם")

    # ── Cross-format via dispatcher ───────────────────────────────────

    def test_generate_export_unicode_all_formats(self):
        """generate_export should route unicode data correctly in all formats."""
        for ext, parser_fn in [
            (".json", lambda p: json.loads(open(p, encoding="utf-8").read())),
            (".csv", lambda p: list(csv.reader(open(p, newline="", encoding="utf-8")))),
            (".xml", lambda p: ET.parse(p)),
        ]:
            self.path = tempfile.NamedTemporaryFile(suffix=ext, delete=False).name
            try:
                generate_export(
                    self._unicode_results,
                    "http://café.example.com",
                    3, 1.0, self.path,
                    errors_count=1, retries=2,
                )
                with open(self.path, encoding="utf-8") as f:
                    content = f.read()
                self.assertIn("", content, f"{ext} missing emoji in output")
                self.assertIn("日本語", content, f"{ext} missing CJK in output")
                self.assertIn("שלום", content, f"{ext} missing RTL in output")
            finally:
                os.unlink(self.path)


if __name__ == "__main__":
    unittest.main()
