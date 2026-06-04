"""
DirForge — HTML Report Generator
═════════════════════════════════
Generates professional HTML reports with dark theme,
color-coded findings, and scan summary.
"""

import os
import html
from datetime import datetime


REPORT_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>DirForge Report — {target}</title>
    <style>
        :root {{
            --bg: #0a0e17;
            --bg-card: #111827;
            --bg-tertiary: #1a2332;
            --border: #1e3a5f;
            --text: #e2e8f0;
            --text-muted: #64748b;
            --text-secondary: #94a3b8;
            --accent: #3b82f6;
            --green: #22c55e;
            --yellow: #f59e0b;
            --red: #ef4444;
            --orange: #f97316;
            --radius: 8px;
            --radius-lg: 12px;
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg);
            color: var(--text);
            line-height: 1.6;
        }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 40px 20px; }}

        /* Header */
        .header {{
            text-align: center;
            padding: 40px 0;
            border-bottom: 1px solid var(--border);
            margin-bottom: 40px;
        }}
        .header h1 {{
            font-size: 32px;
            font-weight: 700;
            margin-bottom: 8px;
            background: linear-gradient(135deg, var(--accent), #8b5cf6);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        .header .meta {{ color: var(--text-muted); font-size: 14px; }}
        .header .stats {{
            display: flex; justify-content: center; gap: 32px; margin-top: 20px;
        }}
        .header .stat {{
            text-align: center; padding: 16px 24px; background: var(--bg-card);
            border: 1px solid var(--border); border-radius: var(--radius);
        }}
        .header .stat .value {{ font-size: 28px; font-weight: 700; }}
        .header .stat .label {{ font-size: 12px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; margin-top: 4px; }}

        /* Results Section */
        .results {{ margin-top: 32px; }}
        .result-card {{
            background: var(--bg-card); border: 1px solid var(--border);
            border-radius: var(--radius); margin-bottom: 8px; overflow: hidden;
        }}
        .result-card.interesting {{ border-color: var(--red); }}
        .result-header {{
            display: flex; align-items: center; gap: 12px;
            padding: 12px 16px; cursor: pointer;
            transition: background 0.2s;
        }}
        .result-header:hover {{ background: var(--bg-tertiary); }}
        .status-badge {{
            display: inline-flex; align-items: center; gap: 4px;
            padding: 4px 12px; border-radius: 20px;
            font-size: 13px; font-weight: 700; min-width: 60px; justify-content: center;
        }}
        .status-2xx {{ background: rgba(34,197,94,0.15); color: var(--green); }}
        .status-3xx {{ background: rgba(245,158,11,0.15); color: var(--yellow); }}
        .status-4xx {{ background: rgba(239,68,68,0.15); color: var(--red); }}
        .status-5xx {{ background: rgba(239,68,68,0.15); color: var(--red); }}
        .path-text {{ font-family: 'Courier New', monospace; font-size: 13px; flex: 1; word-break: break-all; }}
        .path-text a {{ color: var(--accent); text-decoration: none; }}
        .path-text a:hover {{ text-decoration: underline; }}
        .meta-info {{ font-size: 12px; color: var(--text-muted); white-space: nowrap; }}
        .interesting-badge {{
            padding: 2px 8px; border-radius: 4px;
            font-size: 10px; font-weight: 700; text-transform: uppercase;
            background: rgba(239,68,68,0.2); color: var(--red);
        }}
        .result-details {{
            padding: 12px 16px; border-top: 1px solid var(--border);
            font-size: 13px; display: none;
        }}
        .result-details table {{ width: 100%; border-collapse: collapse; }}
        .result-details td {{ padding: 4px 12px 4px 0; }}
        .result-details td:first-child {{ color: var(--text-muted); width: 120px; }}

        /* Status Code Legend */
        .legend {{
            display: flex; gap: 16px; justify-content: center;
            margin: 24px 0; flex-wrap: wrap;
        }}
        .legend-item {{
            display: flex; align-items: center; gap: 6px;
            font-size: 13px; color: var(--text-secondary);
        }}
        .legend-dot {{
            width: 10px; height: 10px; border-radius: 50%;
        }}

        /* Interesting Section */
        .section-title {{
            font-size: 18px; font-weight: 600; margin: 32px 0 16px;
            padding-bottom: 8px; border-bottom: 1px solid var(--border);
        }}

        /* Footer */
        .footer {{
            text-align: center; padding: 20px; color: var(--text-muted);
            font-size: 13px; border-top: 1px solid var(--border); margin-top: 40px;
        }}

        @media (max-width: 600px) {{
            .container {{ padding: 20px 12px; }}
            .header .stats {{ flex-direction: column; gap: 8px; }}
            .result-header {{ flex-wrap: wrap; }}
            .meta-info {{ white-space: normal; }}
        }}
    </style>
    <script>
        function toggleDetails(id) {{
            var details = document.getElementById('details-' + id);
            if (details.style.display === 'block') {{
                details.style.display = 'none';
            }} else {{
                details.style.display = 'block';
            }}
        }}
    </script>
</head>
<body>
    <div class="container">
        {content}
        <div class="footer">
            <p>Generated by <strong>DirForge</strong> — Web Directory & Resource Brute-Forcer</p>
            <p style="font-size: 12px; margin-top: 4px;">{generated_at}</p>
            <p style="font-size: 12px; margin-top: 6px; color: var(--text-muted);">Built with  by <a href="https://github.com/godes" style="color: var(--accent); text-decoration: none;">godes</a></p>
        </div>
    </div>
</body>
</html>"""


def _status_class(code: int) -> str:
    """Get CSS class for status code."""
    if 200 <= code < 300:
        return "status-2xx"
    elif 300 <= code < 400:
        return "status-3xx"
    elif 400 <= code < 500:
        return "status-4xx"
    else:
        return "status-5xx"


def _format_size(size: int) -> str:
    if size == 0:
        return "0 B"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def generate_report(
    results: list,
    target: str,
    total_scanned: int,
    duration: float,
    output_path: str,
    errors_count: int = 0,
    retries: int = 0,
):
    """Generate an HTML report from scan results."""
    interesting = [r for r in results if r.interesting]
    normal = [r for r in results if not r.interesting]

    # Count by status
    status_counts = {}
    for r in results:
        sc = r.status_code
        status_counts[sc] = status_counts.get(sc, 0) + 1

    content_parts = []

    # Header with stats
    retry_stat = ""
    if retries > 0:
        retry_stat = f'''
            <div class="stat">
                <div class="value" style="color: var(--orange);">{retries}</div>
                <div class="label">Retries (429/503)</div>
            </div>
        '''

    header = f"""
    <div class="header">
        <h1>DirForge Scan Report</h1>
        <div class="meta">
            Target: <strong>{html.escape(target)}</strong>
            &middot; {datetime.now().strftime('%Y-%m-%d %H:%M')}
            &middot; {total_scanned} paths scanned
        </div>
        <div class="stats">
            <div class="stat">
                <div class="value" style="color: var(--accent);">{html.escape(target)}</div>
                <div class="label">Target</div>
            </div>
            <div class="stat">
                <div class="value" style="color: var(--green);">{len(results)}</div>
                <div class="label">Found</div>
            </div>
            <div class="stat">
                <div class="value" style="color: var(--red);">{len(interesting)}</div>
                <div class="label">Interesting</div>
            </div>
            <div class="stat">
                <div class="value" style="color: var(--yellow);">{errors_count}</div>
                <div class="label">Errors</div>
            </div>{retry_stat}
            <div class="stat">
                <div class="value" style="color: var(--accent);">{duration:.1f}s</div>
                <div class="label">Duration</div>
            </div>
        </div>
    </div>
    """
    content_parts.append(header)

    # Legend
    legend_html = '<div class="legend">'
    for code in sorted(status_counts.keys()):
        color = "var(--green)" if 200 <= code < 300 else "var(--yellow)" if 300 <= code < 400 else "var(--red)"
        legend_html += f'<div class="legend-item"><span class="legend-dot" style="background: {color};"></span>{code} ({status_counts[code]})</div>'
    legend_html += "</div>"
    content_parts.append(legend_html)

    # Interesting findings
    if interesting:
        content_parts.append('<h2 class="section-title" style="color: var(--red);"> Interesting Findings</h2>')
        for r in interesting:
            content_parts.append(_build_result_card(r, True))

    # All findings
    content_parts.append(f'<h2 class="section-title"> All Results ({len(results)} total)</h2>')
    for r in normal:
        content_parts.append(_build_result_card(r, False))

    content = "\n".join(content_parts)
    output_html = REPORT_TEMPLATE.format(
        target=html.escape(target),
        content=content,
        generated_at=f"Generated on {datetime.now().strftime('%B %d, %Y at %H:%M:%S')}",
    )

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(output_html)

    return os.path.abspath(output_path)


_card_counter = 0


def _build_result_card(r, is_interesting: bool) -> str:
    global _card_counter
    _card_counter += 1
    card_id = _card_counter
    """Build HTML for a single result card."""
    status_class = _status_class(r.status_code)
    size_str = _format_size(r.content_length)
    interesting_class = " interesting" if is_interesting else ""
    status_label = {200: "OK", 201: "Created", 204: "No Content",
                    301: "Moved", 302: "Found", 303: "See Other",
                    307: "Temp Redirect", 308: "Perm Redirect",
                    400: "Bad Request", 401: "Unauthorized", 403: "Forbidden",
                    404: "Not Found", 405: "Method Not Allowed",
                    429: "Rate Limited", 500: "Server Error", 502: "Bad Gateway",
                    503: "Unavailable"}.get(r.status_code, "")

    details_rows = ""
    if r.title:
        details_rows += f"<tr><td>Title</td><td>{html.escape(r.title)}</td></tr>"
    if r.content_type:
        details_rows += f"<tr><td>Content Type</td><td>{html.escape(r.content_type)}</td></tr>"
    if r.server:
        details_rows += f"<tr><td>Server</td><td>{html.escape(r.server)}</td></tr>"
    if r.redirect_url:
        details_rows += f"<tr><td>Redirects To</td><td>{html.escape(r.redirect_url)}</td></tr>"
    details_rows += f"<tr><td>Content Length</td><td>{size_str}</td></tr>"
    details_rows += f"<tr><td>Response Time</td><td>{r.response_time}s</td></tr>"

    interesting_badge = '<span class="interesting-badge"> Interesting</span>' if is_interesting else ""

    return f"""
    <div class="result-card{interesting_class}">
        <div class="result-header" onclick="toggleDetails({card_id})">
            <span class="status-badge {status_class}">{r.status_code} {status_label}</span>
            <span class="path-text"><a href="{html.escape(r.url)}" target="_blank" rel="noopener">{html.escape(r.path)}</a></span>
            <span class="meta-info">{size_str}</span>
            {interesting_badge}
        </div>
        <div class="result-details" id="details-{card_id}">
            <table>{details_rows}</table>
        </div>
    </div>
    """
