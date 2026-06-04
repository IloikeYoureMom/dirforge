"""DirForge — Multi-Format Report Exporters
══════════════════════════════════════════
Export scan results to JSON, CSV, and XML formats.
"""

import os
import csv
import json
from datetime import datetime
from xml.sax.saxutils import escape as xml_escape
from typing import Any


def _format_size(size: int) -> str:
    """Format byte size to human-readable string."""
    if size == 0:
        return "0 B"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def _result_to_dict(r, target: str) -> dict[str, Any]:
    """Convert a ScanResult to a plain dictionary for export."""
    return {
        "url": r.url,
        "path": r.path,
        "status_code": r.status_code,
        "content_length": r.content_length,
        "content_length_display": _format_size(r.content_length),
        "content_type": r.content_type,
        "title": r.title,
        "server": r.server,
        "is_redirect": r.is_redirect,
        "redirect_url": r.redirect_url,
        "response_time": r.response_time,
        "interesting": r.interesting,
        "depth": r.depth,
    }


def _build_metadata(
    target: str,
    total_scanned: int,
    duration: float,
    errors_count: int,
    retries: int,
) -> dict[str, Any]:
    return {
        "tool": "DirForge",
        "version": "1.1.0",
        "author": "godes",
        "generated_at": datetime.now().isoformat(),
        "target": target,
        "total_scanned": total_scanned,
        "total_found": 0,
        "duration_seconds": round(duration, 2),
        "errors": errors_count,
        "retries": retries,
    }


# ── JSON Exporter ─────────────────────────────────────────────────────


def export_json(
    results: list,
    target: str,
    total_scanned: int,
    duration: float,
    output_path: str,
    errors_count: int = 0,
    retries: int = 0,
) -> str:
    """Export results as a JSON file with scan metadata."""
    metadata = _build_metadata(target, total_scanned, duration, errors_count, retries)
    metadata["total_found"] = len(results)

    data = {
        "metadata": metadata,
        "results": [_result_to_dict(r, target) for r in results],
        "status_breakdown": _build_status_breakdown(results),
    }

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    return os.path.abspath(output_path)


# ── CSV Exporter ──────────────────────────────────────────────────────


def export_csv(
    results: list,
    target: str,
    total_scanned: int,
    duration: float,
    output_path: str,
    errors_count: int = 0,
    retries: int = 0,
) -> str:
    """Export results as a CSV file with scan metadata as a header section."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        # Metadata header rows (prefixed with #)
        writer = csv.writer(f)
        writer.writerow(["#", "DirForge Scan Report"])
        writer.writerow(["#", "Author:", "godes"])
        writer.writerow(["#", "Generated:", datetime.now().isoformat()])
        writer.writerow(["#", "Target:", target])
        writer.writerow(["#", f"Scanned: {total_scanned} | Found: {len(results)} | "
                                f"Duration: {duration:.1f}s | Errors: {errors_count} | "
                                f"Retries: {retries}"])
        writer.writerow([])

        # Column headers
        writer.writerow([
            "url", "path", "status_code", "content_length", "content_length_display",
            "content_type", "title", "server", "is_redirect", "redirect_url",
            "response_time", "interesting", "depth",
        ])

        # Data rows
        for r in results:
            writer.writerow([
                r.url, r.path, r.status_code, r.content_length,
                _format_size(r.content_length), r.content_type,
                r.title, r.server, r.is_redirect, r.redirect_url,
                r.response_time, r.interesting, r.depth,
            ])

    return os.path.abspath(output_path)


# ── XML Exporter ──────────────────────────────────────────────────────


def export_xml(
    results: list,
    target: str,
    total_scanned: int,
    duration: float,
    output_path: str,
    errors_count: int = 0,
    retries: int = 0,
) -> str:
    """Export results as an XML file with scan metadata."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    interesting_count = len([r for r in results if r.interesting])
    status_counts = _build_status_breakdown(results)
    summary_str = (
        f"Scanned: {total_scanned} | Found: {len(results)} | "
        f"Interesting: {interesting_count} | Duration: {duration:.1f}s | "
        f"Errors: {errors_count} | Retries: {retries}"
    )

    parts = []
    parts.append('<?xml version="1.0" encoding="UTF-8"?>')
    parts.append(f'<dirforge_scan target="{xml_escape(target, {'"': "&quot;"})}"'
                 f' generated="{datetime.now().isoformat()}"'
                 f' version="1.1.0"'
                 f' author="godes">')
    parts.append(f"  <metadata>")
    parts.append(f"    <summary>{xml_escape(summary_str)}</summary>")
    parts.append(f"    <total_scanned>{total_scanned}</total_scanned>")
    parts.append(f"    <total_found>{len(results)}</total_found>")
    parts.append(f"    <duration_seconds>{duration:.2f}</duration_seconds>")
    parts.append(f"    <errors>{errors_count}</errors>")
    parts.append(f"    <retries>{retries}</retries>")
    parts.append(f"    <interesting_count>{interesting_count}</interesting_count>")
    parts.append(f"    <status_breakdown>")
    for code in sorted(status_counts.keys()):
        parts.append(f'      <status code="{code}" count="{status_counts[code]}"/>')
    parts.append(f"    </status_breakdown>")
    parts.append(f"  </metadata>")
    parts.append(f"  <results count=\"{len(results)}\">")

    for r in results:
        parts.append(f'    <result interesting="{str(r.interesting).lower()}"'
                     f' depth="{r.depth}">')
        parts.append(f"      <url>{xml_escape(r.url)}</url>")
        parts.append(f"      <path>{xml_escape(r.path)}</path>")
        parts.append(f"      <status_code>{r.status_code}</status_code>")
        parts.append(f"      <content_length>{r.content_length}</content_length>")
        parts.append(f"      <content_length_display>{xml_escape(_format_size(r.content_length))}</content_length_display>")
        parts.append(f"      <content_type>{xml_escape(r.content_type)}</content_type>")
        parts.append(f"      <title>{xml_escape(r.title)}</title>")
        parts.append(f"      <server>{xml_escape(r.server)}</server>")
        parts.append(f"      <is_redirect>{str(r.is_redirect).lower()}</is_redirect>")
        parts.append(f"      <redirect_url>{xml_escape(r.redirect_url)}</redirect_url>")
        parts.append(f"      <response_time>{r.response_time}</response_time>")
        parts.append(f"    </result>")

    parts.append(f"  </results>")
    parts.append(f"</dirforge_scan>")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")

    return os.path.abspath(output_path)


# ── Helpers ───────────────────────────────────────────────────────────


def _build_status_breakdown(results: list) -> dict[int, int]:
    """Build a dict of status_code -> count."""
    counts: dict[int, int] = {}
    for r in results:
        counts[r.status_code] = counts.get(r.status_code, 0) + 1
    return counts


def generate_export(
    results: list,
    target: str,
    total_scanned: int,
    duration: float,
    output_path: str,
    errors_count: int = 0,
    retries: int = 0,
) -> str:
    """Detect format from file extension and route to the right exporter.

    Supports: .json → JSON, .csv → CSV, .xml → XML
    Falls back to JSON for unknown extensions.
    """
    ext = os.path.splitext(output_path)[1].lower()

    exporters = {
        ".json": export_json,
        ".csv": export_csv,
        ".xml": export_xml,
    }

    exporter = exporters.get(ext, export_json)

    return exporter(
        results=results,
        target=target,
        total_scanned=total_scanned,
        duration=duration,
        output_path=output_path,
        errors_count=errors_count,
        retries=retries,
    )
