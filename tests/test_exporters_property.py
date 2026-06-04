"""Property-based tests for DirForge's multi-format export using Hypothesis.

Tests roundtrip invariants for JSON, CSV, and XML export formats
with randomly generated ScanResult data.
"""

import os
import json
import csv
import tempfile
import xml.etree.ElementTree as ET

import sys
sys.path.insert(0, "dirforge")

from hypothesis import given, strategies as st, settings

from dirforge.exporters import (
    generate_export,
    export_json,
    export_csv,
    export_xml,
)
from dirforge.scanner import ScanResult


# ── Hypothesis strategies for generating ScanResult-like data ─────────


status_codes = st.sampled_from([
    200, 201, 204, 301, 302, 303, 307, 308,
    400, 401, 403, 404, 405, 408, 429,
    500, 502, 503,
])

# XML-invalid control characters to exclude (everything below 0x20 except \t, \n, \r)
_control_chars = "".join(chr(c) for c in range(0x01, 0x09)) + chr(0x0B) + chr(0x0C) + "".join(chr(c) for c in range(0x0E, 0x20))

# URLs: avoid completely empty or whitespace-only
url_str = st.text(
    alphabet=st.characters(
        blacklist_categories=("Cs",),
        blacklist_characters="\x00" + _control_chars,
    ),
    min_size=1,
    max_size=100,
).map(lambda s: "http://x.com/" + s.replace("\n", "").replace("\r", "").replace(",", "_"))

path_str = st.text(
    alphabet=st.characters(
        blacklist_categories=("Cs",),
        blacklist_characters="\x00" + _control_chars,
    ),
    min_size=0,
    max_size=50,
).map(lambda s: s.replace("\n", "").replace("\r", "").replace(",", "_"))

title_str = st.text(
    alphabet=st.characters(
        blacklist_categories=("Cs",),
        blacklist_characters="\x00" + _control_chars,
    ),
    min_size=0,
    max_size=80,
)

# Strategy for a single ScanResult
scan_result = st.builds(
    ScanResult,
    url=url_str,
    path=path_str,
    status_code=status_codes,
    content_length=st.integers(min_value=0, max_value=10_000_000),
    content_type=st.sampled_from([
        "", "text/html", "application/json", "text/plain",
        "image/png", "application/xml", "text/css",
    ]),
    title=title_str,
    server=st.sampled_from(["", "nginx", "Apache", "Cloudflare", "IIS"]),
    is_redirect=st.booleans(),
    redirect_url=url_str,
    response_time=st.floats(min_value=0.0, max_value=30.0, allow_nan=False, allow_infinity=False),
    interesting=st.booleans(),
    depth=st.integers(min_value=0, max_value=10),
)

# Strategy for a list of ScanResults (0 to 3)
scan_result_list = st.lists(scan_result, min_size=0, max_size=3)


# ── Helper: temp file cleanup ─────────────────────────────────────────


def _tmp_path(suffix: str) -> str:
    """Create a temp file path and return it (no file created)."""
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    path = tmp.name
    tmp.close()
    os.unlink(path)  # remove empty file, keep the name for writing
    return path


def _cleanup(path: str) -> None:
    """Remove a temp file, ignoring if it doesn't exist."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


# ── JSON property tests ───────────────────────────────────────────────


class TestJsonProperties:
    """Property-based tests for JSON export."""

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_json_parseable(self, results):
        """JSON output must always be syntactically valid JSON."""
        path = _tmp_path(".json")
        try:
            export_json(results, "http://target.test", 42, 3.14, path,
                        errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            assert isinstance(data, dict)
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_json_roundtrip_result_count(self, results):
        """Number of results must survive the JSON roundtrip."""
        path = _tmp_path(".json")
        try:
            export_json(results, "http://target.test", 42, 3.14, path,
                        errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            assert len(data["results"]) == len(results)
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_json_roundtrip_status_codes(self, results):
        """All status codes must survive the JSON roundtrip exactly."""
        path = _tmp_path(".json")
        try:
            export_json(results, "http://target.test", 42, 3.14, path,
                        errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            exported_codes = [r["status_code"] for r in data["results"]]
            original_codes = [r.status_code for r in results]
            assert exported_codes == original_codes
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_json_roundtrip_paths(self, results):
        """All paths must survive the JSON roundtrip exactly."""
        path = _tmp_path(".json")
        try:
            export_json(results, "http://target.test", 42, 3.14, path,
                        errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            exported_paths = [r["path"] for r in data["results"]]
            original_paths = [r.path for r in results]
            assert exported_paths == original_paths
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_json_metadata_fields(self, results):
        """Metadata fields must be present and correct."""
        path = _tmp_path(".json")
        try:
            export_json(results, "http://target.test", 42, 3.14, path,
                        errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            meta = data["metadata"]
            assert meta["tool"] == "DirForge"
            assert meta["total_scanned"] == 42
            assert meta["total_found"] == len(results)
            assert meta["duration_seconds"] == 3.14
            assert meta["errors"] == 1
            assert meta["retries"] == 2
            assert meta["target"] == "http://target.test"
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_json_status_breakdown(self, results):
        """Status breakdown must have correct counts."""
        path = _tmp_path(".json")
        try:
            export_json(results, "http://target.test", 42, 3.14, path,
                        errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            expected = {}
            for r in results:
                expected[r.status_code] = expected.get(r.status_code, 0) + 1
            # Hypothesis serializes ints → string keys
            expected_str = {str(k): v for k, v in expected.items()}
            assert data["status_breakdown"] == expected_str
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_json_interesting_flag(self, results):
        """Interesting flag must survive JSON roundtrip."""
        path = _tmp_path(".json")
        try:
            export_json(results, "http://target.test", 42, 3.14, path,
                        errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            exported = [r["interesting"] for r in data["results"]]
            original = [r.interesting for r in results]
            assert exported == original
        finally:
            _cleanup(path)


# ── CSV property tests ────────────────────────────────────────────────


class TestCsvProperties:
    """Property-based tests for CSV export."""

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_csv_parseable(self, results):
        """CSV output must always be parseable by csv.reader."""
        path = _tmp_path(".csv")
        try:
            export_csv(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            assert len(rows) > 0
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_csv_result_count(self, results):
        """Number of data rows in CSV must match number of results."""
        path = _tmp_path(".csv")
        try:
            export_csv(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            data_rows = [r for r in rows if r and r[0].startswith("http")]
            assert len(data_rows) == len(results)
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_csv_column_headers_present(self, results):
        """CSV must have expected column headers."""
        path = _tmp_path(".csv")
        try:
            export_csv(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            headers = None
            for row in rows:
                if row and row[0] == "url":
                    headers = row
                    break
            assert headers is not None
            assert "path" in headers
            assert "status_code" in headers
            assert "title" in headers
            assert "interesting" in headers
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_csv_paths_roundtrip(self, results):
        """Paths must survive CSV roundtrip (via csv.reader)."""
        path = _tmp_path(".csv")
        try:
            export_csv(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            data_rows = [r for r in rows if r and r[0].startswith("http")]
            assert len(data_rows) == len(results)
            for i, row in enumerate(data_rows):
                assert row[1] == results[i].path, (
                    f"Path mismatch at {i}: got {row[1]!r}, expected {results[i].path!r}"
                )
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_csv_status_codes_roundtrip(self, results):
        """Status codes must survive CSV roundtrip as strings."""
        path = _tmp_path(".csv")
        try:
            export_csv(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            data_rows = [r for r in rows if r and r[0].startswith("http")]
            for i, row in enumerate(data_rows):
                assert row[2] == str(results[i].status_code), (
                    f"Status code mismatch at {i}"
                )
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=30)
    def test_csv_metadata_header(self, results):
        """CSV must contain metadata header with target and scan info."""
        path = _tmp_path(".csv")
        try:
            export_csv(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            assert "DirForge Scan Report" in text
            assert "http://target.test" in text
            assert "Retries: 2" in text
            assert "Errors: 1" in text
        finally:
            _cleanup(path)


# ── XML property tests ────────────────────────────────────────────────


class TestXmlProperties:
    """Property-based tests for XML export."""

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_xml_parseable(self, results):
        """XML output must always be well-formed and parseable."""
        path = _tmp_path(".xml")
        try:
            export_xml(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            tree = ET.parse(path)
            root = tree.getroot()
            assert root.tag == "dirforge_scan"
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_xml_result_count(self, results):
        """Number of <result> elements must match number of results."""
        path = _tmp_path(".xml")
        try:
            export_xml(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            tree = ET.parse(path)
            result_elems = tree.getroot().find("results").findall("result")
            assert len(result_elems) == len(results)
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_xml_paths_roundtrip(self, results):
        """Paths must survive XML roundtrip (empty path → None in XML)."""
        path = _tmp_path(".xml")
        try:
            export_xml(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            tree = ET.parse(path)
            result_elems = tree.getroot().find("results").findall("result")
            for i, elem in enumerate(result_elems):
                actual = elem.find("path").text if elem.find("path").text is not None else ""
                assert actual == results[i].path, (
                    f"Path mismatch at {i}: {actual!r} != {results[i].path!r}"
                )
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_xml_status_codes_roundtrip(self, results):
        """Status codes must survive XML roundtrip."""
        path = _tmp_path(".xml")
        try:
            export_xml(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            tree = ET.parse(path)
            result_elems = tree.getroot().find("results").findall("result")
            for i, elem in enumerate(result_elems):
                assert elem.find("status_code").text == str(results[i].status_code)
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_xml_metadata_fields(self, results):
        """XML metadata fields must contain correct values."""
        path = _tmp_path(".xml")
        try:
            export_xml(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            tree = ET.parse(path)
            meta = tree.getroot().find("metadata")
            assert meta.find("total_scanned").text == "42"
            assert meta.find("total_found").text == str(len(results))
            assert meta.find("duration_seconds").text == "3.14"
            assert meta.find("errors").text == "1"
            assert meta.find("retries").text == "2"
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_xml_xml_declaration(self, results):
        """XML output should start with the XML declaration."""
        path = _tmp_path(".xml")
        try:
            export_xml(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            with open(path, encoding="utf-8") as f:
                first_line = f.readline()
            assert first_line.startswith('<?xml version="1.0"')
        finally:
            _cleanup(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_xml_title_roundtrip(self, results):
        """Titles must survive XML roundtrip (None → '', \\r → \\n in XML)."""
        path = _tmp_path(".xml")
        try:
            export_xml(results, "http://target.test", 42, 3.14, path,
                       errors_count=1, retries=2)
            tree = ET.parse(path)
            result_elems = tree.getroot().find("results").findall("result")
            for i, elem in enumerate(result_elems):
                title_elem = elem.find("title")
                # title_elem.text is None for empty elements,
                # and XML normalizes \r\n and \r to \n
                actual = title_elem.text if title_elem.text is not None else ""
                expected = results[i].title.replace("\r\n", "\n").replace("\r", "\n")
                assert actual == expected, f"Title mismatch at {i}: {actual!r} != {expected!r}"
        finally:
            _cleanup(path)


# ── Cross-format dispatcher property tests ────────────────────────────


class TestGenerateExportProperties:
    """Property-based tests for the generate_export dispatcher."""

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_generate_export_json_routing(self, results):
        """.json extension should route to JSON exporter."""
        path = _tmp_path(".json")
        try:
            generate_export(results, "http://target.test", 10, 1.0, path,
                            errors_count=0, retries=0)
            with open(path, encoding="utf-8") as f:
                json.load(f)  # should not raise
        finally:
            os.unlink(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_generate_export_csv_routing(self, results):
        """.csv extension should route to CSV exporter."""
        path = _tmp_path(".csv")
        try:
            generate_export(results, "http://target.test", 10, 1.0, path,
                            errors_count=0, retries=0)
            with open(path, newline="", encoding="utf-8") as f:
                list(csv.reader(f))  # should not raise
        finally:
            os.unlink(path)

    @given(results=scan_result_list)
    @settings(max_examples=20)
    def test_generate_export_xml_routing(self, results):
        """.xml extension should route to XML exporter."""
        path = _tmp_path(".xml")
        try:
            generate_export(results, "http://target.test", 10, 1.0, path,
                            errors_count=0, retries=0)
            ET.parse(path)  # should not raise
        finally:
            os.unlink(path)

    @given(results=scan_result_list)
    @settings(max_examples=15)
    def test_generate_export_result_count_all_formats(self, results):
        """All formats should preserve the result count when routed via generate_export."""
        for ext in (".json", ".csv", ".xml"):
            path = _tmp_path(ext)
            try:
                generate_export(results, "http://target.test", 10, 1.0, path,
                                errors_count=0, retries=0)

                if ext == ".json":
                    with open(path) as f:
                        data = json.load(f)
                    count = len(data["results"])
                elif ext == ".csv":
                    with open(path, newline="", encoding="utf-8") as f:
                        rows = list(csv.reader(f))
                    count = len([r for r in rows if r and r[0].startswith("http")])
                else:  # .xml
                    tree = ET.parse(path)
                    count = len(tree.getroot().find("results").findall("result"))

                assert count == len(results), (
                    f"Result count mismatch for {ext}: {count} != {len(results)}"
                )
            finally:
                _cleanup(path)
