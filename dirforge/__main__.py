#!/usr/bin/env python3
"""
DirForge — Web Directory & Resource Brute-Forcer
══════════════════════════════════════════════════
High-speed web directory enumeration tool.

Usage:
    python -m dirforge https://example.com
    python -m dirforge example.com -t 50 -e .php,.asp
    python -m dirforge https://example.com -o report.html
    python -m dirforge https://example.com --show 200,301,403
"""

import os
import sys
import time
import threading
import argparse

from . import __version__
from .cli import (
    console,
    print_banner,
    print_target_header,
    print_result_table,
    print_summary_table,
    print_error,
    create_progress,
)
from .report import generate_report
from .exporters import generate_export
from .scanner import DirForgeScanner
from .wordlist import get_unique_wordlist, load_wordlist_from_file


def main():
    parser = argparse.ArgumentParser(
        prog="dirforge",
        description="DirForge — Web Directory & Resource Brute-Forcer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  dirforge https://example.com
  dirforge example.com -t 50
  dirforge https://example.com -e .php,.html,.asp
  dirforge https://example.com -o report.html
  dirforge https://example.com -s 200,301,403 --no-redirects
  dirforge https://example.com -w 10 --timeout 3
        """,
    )

    parser.add_argument(
        "--version", "-v",
        action="version",
        version=f"DirForge v{__version__}",
    )

    parser.add_argument(
        "target",
        help="Target URL or domain (e.g. https://example.com)",
    )

    parser.add_argument(
        "--threads", "-t",
        type=int,
        default=20,
        help="Number of concurrent threads (default: 20, max: 50)",
    )

    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Request timeout in seconds (default: 5)",
    )

    parser.add_argument(
        "--extensions", "-e",
        default="",
        help="File extensions to try, comma-separated (e.g. .php,.asp,.html)",
    )

    parser.add_argument(
        "--show", "-s",
        default="200,204,301,302,303,307,308,401,403,405,500",
        help="Status codes to show, comma-separated (default: 200,204,301,302,303,307,308,401,403,405,500)",
    )

    parser.add_argument(
        "--recursive", "-r",
        action="store_true",
        default=False,
        help="Recursively scan discovered directories (default: off)",
    )

    parser.add_argument(
        "--max-depth",
        type=int,
        default=2,
        help="Maximum recursion depth (default: 2, requires --recursive)",
    )

    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Save report to file (.html, .json, .csv, .xml — auto-detected from extension)",
    )

    parser.add_argument(
        "--follow-redirects",
        action="store_true",
        default=False,
        help="Follow redirects instead of capturing them",
    )

    parser.add_argument(
        "--wordlist", "-w",
        default=None,
        help="Path to custom wordlist file (one path per line, # for comments)",
    )

    parser.add_argument(
        "--delay", "-d",
        type=float,
        default=0.0,
        help="Delay between requests in seconds for stealth (default: 0 = no delay)",
    )

    parser.add_argument(
        "--jitter",
        type=float,
        default=0.5,
        help="Random jitter added to delay in seconds (default: 0.5, only used with --delay)",
    )

    parser.add_argument(
        "--progress-interval", "-p",
        type=float,
        default=0.1,
        help="Progress update interval in seconds (default: 0.1, increase for stealth mode to reduce spam)",
    )

    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Max retries on 429/503 with exponential backoff (default: 3, 0 = no retry)",
    )

    parser.add_argument(
        "--user-agent", "-ua",
        default="DirForge/1.0",
        help="Custom User-Agent header",
    )

    args = parser.parse_args()

    print_banner()

    # Parse extensions
    extensions = []
    if args.extensions:
        extensions = [f".{e.strip().lstrip('.')}" for e in args.extensions.split(",") if e.strip()]

    # Parse status codes
    try:
        show_status = [int(s.strip()) for s in args.show.split(",") if s.strip()]
    except ValueError:
        print_error("Invalid status codes in --show. Use comma-separated numbers like: 200,301,403")
        sys.exit(1)

    # Load wordlist
    wordlist = None
    wordlist_source = "built-in"

    if args.wordlist:
        try:
            wordlist = load_wordlist_from_file(args.wordlist)
            wordlist_source = f"custom ({args.wordlist})"
            console.print(f"[dim] Loaded {len(wordlist)} paths from custom wordlist[/dim]")
        except FileNotFoundError:
            print_error(f"Wordlist file not found: {args.wordlist}")
            sys.exit(1)
        except Exception as e:
            print_error(f"Failed to load wordlist: {e}")
            sys.exit(1)

    if wordlist is None:
        wordlist = get_unique_wordlist()
        console.print(f"[dim] Loaded {len(wordlist)} unique paths ({wordlist_source})[/dim]")

    if extensions:
        expanded_count = len(wordlist) * (1 + len(extensions))
        console.print(f"[dim] {len(extensions)} extension(s): {', '.join(extensions)}[/dim]")
        console.print(f"[dim] Expanded to ~{expanded_count} total requests[/dim]")
    console.print()

    # Create scanner
    scanner = DirForgeScanner(
        target=args.target,
        wordlist=wordlist,
        threads=args.threads,
        timeout=args.timeout,
        user_agent=args.user_agent,
        follow_redirects=args.follow_redirects,
        show_status=show_status,
        extensions=extensions,
        recursive=args.recursive,
        max_depth=args.max_depth,
        delay=args.delay,
        delay_jitter=args.jitter,
        max_retries=args.max_retries,
    )

    # Calculate estimated total with recursion
    estimated_total = scanner.total
    if args.recursive and args.max_depth > 1:
        estimated_total = scanner.total * args.max_depth

    print_target_header(scanner.target, args.threads, scanner.total)
    if args.recursive:
        console.print(f"[dim] Recursive mode: depth {args.max_depth} (up to ~{estimated_total} paths total)[/dim]")
    if args.delay > 0:
        console.print(f"[dim] Stealth mode: {args.delay}s delay + {args.jitter}s jitter between requests[/dim]")
    if args.max_retries > 0:
        console.print(f"[dim] Auto-retry: up to {args.max_retries}x with exponential backoff on 429/503[/dim]")
    console.print()

    # Auto-adjust progress interval in stealth mode if not explicitly set
    progress_interval = args.progress_interval
    if args.delay > 0 and args.progress_interval == 0.1:
        # Suggest a reasonable interval based on delay
        suggested = round(min(max(args.delay / 2, 0.5), 5.0), 1)
        if suggested > 0.1:
            progress_interval = suggested

    # Run scan with progress
    progress = create_progress(estimated_total if args.recursive else scanner.total)
    task_desc = f"[cyan]Scanning {' recursively ' if args.recursive else ''}( {args.threads} threads)"
    if progress_interval > 0.5:
        task_desc += f" [dim](update every {progress_interval:.1f}s)[/dim]"
    task_desc += "..."

    task = progress.add_task(
        task_desc,
        total=estimated_total if args.recursive else scanner.total,
    )
    progress.start()

    start = time.time()

    # Start scan in background
    results = []
    scan_error = None

    def scan_thread():
        nonlocal results, scan_error
        try:
            results = scanner.start()
        except Exception as e:
            scan_error = str(e)

    thread = threading.Thread(target=scan_thread, daemon=True)
    thread.start()

    # Update progress while scanning (use configurable interval)
    while thread.is_alive():
        progress.update(task, completed=scanner.scanned)
        time.sleep(progress_interval)

    progress.update(task, completed=scanner.total)
    progress.stop()

    thread.join(timeout=2)

    if scan_error:
        print_error(f"Scan failed: {scan_error}")
        sys.exit(1)

    duration = time.time() - start

    # Display results
    console.print()
    console.rule(f"[bold green] Scan Complete[/bold green]")
    console.print()

    if results:
        # Show recursion info if active
        if args.recursive:
            depths = sorted(set(r.depth for r in results))
            depth_counts = {d: len([r for r in results if r.depth == d]) for d in depths}
            depth_str = " | ".join(f"depth {d}: {depth_counts[d]}" for d in depths)
            console.print(f"[dim] {depth_str}[/dim]")
            console.print()

        print_result_table(results)
        print_summary_table(results, scanner.scanned, duration, len(scanner.errors), retries=scanner.retries)
    else:
        console.print("[yellow]No interesting results found for this target.[/yellow]")

    # Generate report
    if args.output:
        try:
            ext = os.path.splitext(args.output)[1].lower() if args.output else ""
            if ext == ".html":
                report_path = generate_report(
                    results=results,
                    target=scanner.target,
                    total_scanned=scanner.scanned,
                    duration=duration,
                    output_path=args.output,
                    errors_count=len(scanner.errors),
                    retries=scanner.retries,
                )
            else:
                report_path = generate_export(
                    results=results,
                    target=scanner.target,
                    total_scanned=scanner.scanned,
                    duration=duration,
                    output_path=args.output,
                    errors_count=len(scanner.errors),
                    retries=scanner.retries,
                )
            format_label = ext.upper().lstrip(".") if ext else "HTML"
            console.print(f"\n[green] {format_label} report saved:[/green] [bold]{report_path}[/bold]")
        except Exception as e:
            console.print(f"\n[red] Failed to generate report: {e}[/red]")

    # Show errors if any
    if scanner.errors:
        console.print(f"\n[yellow]  {len(scanner.errors)} error(s) during scan:[/yellow]")
        for path, err in scanner.errors[:5]:
            console.print(f"  [dim]{path}: {err}[/dim]")
        if len(scanner.errors) > 5:
            console.print(f"  [dim]... and {len(scanner.errors) - 5} more[/dim]")


if __name__ == "__main__":
    main()
