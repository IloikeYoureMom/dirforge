"""
DirForge — CLI Module
═════════════════════
Beautiful terminal interface using Rich library for
professional directory scanning output with color-coded
status codes, progress bars, and summary statistics.
"""

import time
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TaskProgressColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich import box

from . import __version__

console = Console()

# Status code colors for terminal output
STATUS_COLORS = {
    200: "green",       # OK
    201: "green",       # Created
    204: "green",       # No Content
    301: "yellow",      # Moved Permanently
    302: "yellow",      # Found (redirect)
    303: "yellow",      # See Other
    307: "yellow",      # Temporary Redirect
    308: "yellow",      # Permanent Redirect
    400: "red",         # Bad Request
    401: "red",         # Unauthorized
    403: "red",         # Forbidden
    404: "dim",         # Not Found (dimmed)
    405: "red",         # Method Not Allowed
    429: "yellow",      # Too Many Requests
    500: "red",         # Internal Server Error
    502: "red",         # Bad Gateway
    503: "red",         # Service Unavailable
}

STATUS_ICONS = {
    200: "",
    201: "",
    204: "",
    301: "",
    302: "",
    303: "",
    307: "",
    308: "",
    401: "",
    403: "",
    404: "  ",
    405: "",
    429: "",
    500: "",
    502: "",
    503: "",
}


def print_banner():
    """Display DirForge banner."""
    banner = f"""
╔══════════════════════════════════════════════════════╗
║                                                      ║
║     ██████  ██  ██████  ███████  ██████   ██████    ║
║     ██   ██ ██  ██      ██      ██    ██ ██         ║
║     ██   ██ ██  ██      █████   ██    ██ ██   ███   ║
║     ██   ██ ██  ██      ██      ██    ██ ██    ██   ║
║     ██████  ██  ██████  ██       ██████   ██████    ║
║                                                      ║
╚══════════════════════════════════════════════════════╝

        Web Directory & Resource Brute-Forcer v{__version__}
                                      by godes
"""
    console.print(banner, style="bold cyan")


def print_target_header(target: str, threads: int, wordlist_size: int):
    """Print scan configuration header."""
    console.print()
    console.rule(f"[bold yellow] Target: {target}[/bold yellow]")
    console.print(f"[dim]Threads: {threads} | Paths: {wordlist_size} | Started: {time.strftime('%H:%M:%S')}[/dim]")
    console.print()


def print_result_table(results, max_rows: int = 50):
    """Display scan results in a Rich table."""
    if not results:
        console.print("[yellow]No results found for the configured status codes.[/yellow]")
        return

    has_recursive = any(r.depth > 0 for r in results)

    # Split into interesting and normal results
    interesting = [r for r in results if r.interesting]
    normal = [r for r in results if not r.interesting]

    def _depth_tag(r):
        if has_recursive and r.depth > 0:
            return f"[dim](d{r.depth})[/dim] "
        return ""

    # Show interesting findings first with a special header
    if interesting:
        console.print("[bold red] INTERESTING FINDINGS[/bold red]")
        console.print("─" * 60, style="dim")

        for r in interesting[:15]:
            color = STATUS_COLORS.get(r.status_code, "white")
            icon = STATUS_ICONS.get(r.status_code, "  ")
            size_str = _format_size(r.content_length)
            depth_str = _depth_tag(r)
            title_str = f" — {r.title}" if r.title else ""
            redirect_str = f" → {r.redirect_url[:80]}" if r.is_redirect and r.redirect_url else ""

            console.print(
                f"  {icon} [bold {color}]{r.status_code}[/bold {color}] "
                f"{depth_str}[cyan]{r.path}[/cyan] "
                f"[dim]({size_str})[/dim]"
                f"[dim]{title_str}{redirect_str}[/dim]"
            )

        interesting_remaining = len(interesting) - 15
        if interesting_remaining > 0:
            console.print(f"  [dim]... and {interesting_remaining} more interesting findings[/dim]")

        if normal:
            console.print()

    # Show normal results (grouped by status code)
    if normal:
        console.print(f"[bold] All Results ({len(results)} total)[/bold]")
        console.print("─" * 60, style="dim")

        # Group by status code
        status_groups = {}
        for r in normal[:max_rows]:
            status_groups.setdefault(r.status_code, []).append(r)

        for status_code in sorted(status_groups.keys()):
            color = STATUS_COLORS.get(status_code, "white")
            icon = STATUS_ICONS.get(status_code, "  ")
            items = status_groups[status_code]

            console.print(f"  {icon} [bold {color}]HTTP {status_code}[/bold {color}] ({len(items)} found)")

            for r in items[:8]:
                size_str = _format_size(r.content_length)
                depth_str = _depth_tag(r)
                title_str = f" — {r.title[:60]}" if r.title else ""
                redirect_str = f" → {r.redirect_url[:60]}" if r.is_redirect and r.redirect_url else ""

                console.print(
                    f"    └── {depth_str}[cyan]{r.path}[/cyan] "
                    f"[dim]({size_str})[/dim]"
                    f"[dim]{title_str}{redirect_str}[/dim]"
                )

            if len(items) > 8:
                console.print(f"    [dim]... and {len(items) - 8} more[/dim]")

            console.print()


def print_summary_table(results, total_scanned, duration, errors_count, retries=0):
    """Print a summary panel with scan statistics."""
    # Count by status
    status_counts = {}
    for r in results:
        status_counts[r.status_code] = status_counts.get(r.status_code, 0) + 1

    summary = Table.grid(padding=(0, 2))
    summary.add_column()
    summary.add_column()

    summary.add_row("Target", f"[bold cyan]{results[0].url if results else '?'}[/bold cyan]")
    summary.add_row("Scanned", f"[bold]{total_scanned}[/bold] paths")
    summary.add_row("Found", f"[green]{len(results)}[/green] matches")
    summary.add_row("Interesting", f"[bold red]{len([r for r in results if r.interesting])}[/bold red]")

    # Status code breakdown
    status_parts = []
    for code in sorted(status_counts.keys()):
        color = STATUS_COLORS.get(code, "white")
        status_parts.append(f"[{color}]{code}: {status_counts[code]}[/{color}]")
    summary.add_row("Breakdown", " | ".join(status_parts))

    # Retry stats (only show if any retries happened)
    if retries > 0:
        summary.add_row("Retries", f"[yellow]{retries}[/yellow] (429/503 backoff)")

    summary.add_row("Errors", f"[yellow]{errors_count}[/yellow]" if errors_count else "[green]0[/green]")
    summary.add_row("Duration", f"[cyan]{duration:.1f}s[/cyan]")

    console.print(Panel(
        summary,
        title="[bold] Scan Summary[/bold]",
        border_style="cyan",
        box=box.ROUNDED,
    ))


def print_error(message: str):
    """Print an error message."""
    console.print(f"\n[bold red] Error:[/bold red] {message}\n")


def create_progress(wordlist_size: int) -> "Progress":
    """Create a progress bar for scanning."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=None),
        TaskProgressColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console,
    )


def _format_size(bytes_: int) -> str:
    """Format byte size to human-readable string."""
    if bytes_ == 0:
        return "0B"
    if bytes_ < 1024:
        return f"{bytes_}B"
    if bytes_ < 1024 * 1024:
        return f"{bytes_ / 1024:.1f}KB"
    return f"{bytes_ / (1024 * 1024):.1f}MB"
