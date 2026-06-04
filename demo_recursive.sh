#!/bin/bash
# DirForge Recursive Scanning Demo
# This simulates what DirForge looks like against a site with interesting findings

# Slow things down for effect
export TERM=xterm-256color

# Print banner
python3 << 'PYEOF'
import time
import sys

# Simulated DirForge recursive scan output
lines = [
    "",
    "\x1b[96m\x1b[1m",
    "╔══════════════════════════════════════════════════════╗",
    "║                                                      ║",
    "║     ██████  ██  ██████  ███████  ██████   ██████    ║",
    "║     ██   ██ ██  ██      ██      ██    ██ ██         ║",
    "║     ██   ██ ██  ██      █████   ██    ██ ██   ███   ║",
    "║     ██   ██ ██  ██      ██      ██    ██ ██    ██   ║",
    "║     ██████  ██  ██████  ██       ██████   ██████    ║",
    "║                                                      ║",
    "╚══════════════════════════════════════════════════════╝",
    "\x1b[0m",
    "",
    "\x1b[1m        Web Directory & Resource Brute-Forcer v1.0.0\x1b[0m",
    "                                      by godes",
    "",
]

for line in lines:
    print(line)
    sys.stdout.flush()
    time.sleep(0.05)

time.sleep(0.5)

# Configuration
config = [
    "\x1b[2m📋 Loaded 834 unique paths (built-in)\x1b[0m",
    "",
    "",
    "\x1b[33m\x1b[1m──────────────────────── 🎯 Target: https://target.example.com ────────────────────────\x1b[0m",
    "\x1b[2mThreads: 20 | Paths: 931 | Started: 14:15:22\x1b[0m",
    "",
    "\x1b[2m🔁 Recursive mode: depth 3 (up to ~2793 paths total)\x1b[0m",
    "",
]

for line in config:
    print(line)
    sys.stdout.flush()
    time.sleep(0.08)

time.sleep(0.3)

# Phase 1: Root scan
print("\x1b[36mScanning 🔁 recursively (🐎 20 threads)...\x1b[0m")
for i in range(1, 11):
    bar = "█" * i + "░" * (10 - i)
    pct = i * 10
    print(f"\r  \x1b[36m{bar}\x1b[0m {pct}%  \x1b[2mfound: 12 dirs\x1b[0m", end="")
    sys.stdout.flush()
    time.sleep(0.15)

print("\n")

time.sleep(0.3)

# Phase 2: Depth 1 results
print("\x1b[31m\x1b[1m🔥 INTERESTING FINDINGS\x1b[0m")
print("\x1b[2m──────────────────────────────────────────────────\x1b[0m")

findings_depth1 = [
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[36madmin/\x1b[0m", "\x1b[2m(8.2KB) — Admin Dashboard\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[36mapi/\x1b[0m", "\x1b[2m(3.1KB) — API Root\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[36mbackup/\x1b[0m", "\x1b[2m(15.4KB) — Directory listing\x1b[0m"),
    ("\x1b[33m\x1b[1m301\x1b[0m", "\x1b[36mblog/\x1b[0m", "\x1b[2m→ https://target.example.com/blog/\x1b[0m"),
    ("\x1b[33m\x1b[1m301\x1b[0m", "\x1b[36mwp-content/\x1b[0m", "\x1b[2m→ https://target.example.com/wp-content/\x1b[0m"),
    ("\x1b[31m\x1b[1m403\x1b[0m", "\x1b[36m.git/config\x1b[0m", "\x1b[2m(0B)\x1b[0m \x1b[31m🔥\x1b[0m"),
    ("\x1b[31m\x1b[1m403\x1b[0m", "\x1b[36mwp-admin/\x1b[0m", "\x1b[2m(0B)\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[36mrobots.txt\x1b[0m", "\x1b[2m(1.2KB) — Disallowed: /admin/\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[36m.s3/credentials\x1b[0m", "\x1b[2m(0.3KB)\x1b[0m \x1b[31m🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[36mconfig.php\x1b[0m", "\x1b[2m(0.8KB)\x1b[0m \x1b[31m🔥\x1b[0m"),
]

for status, path, rest in findings_depth1:
    print(f"  🟢 {status} {path} {rest}")
    sys.stdout.flush()
    time.sleep(0.1)

time.sleep(0.4)

# Depth 1 scan progress
print()
print("\x1b[2m🔁 Scanning 4 discovered directories at depth 1...\x1b[0m")
for i in range(1, 11):
    bar = "█" * i + "░" * (10 - i)
    pct = i * 10
    print(f"\r  \x1b[36m{bar}\x1b[0m {pct}%  \x1b[2mdirs: admin/, api/, backup/, blog/\x1b[0m", end="")
    sys.stdout.flush()
    time.sleep(0.1)

print("\n\n")

time.sleep(0.3)

# Depth 1 + Depth 2 results mixed
print("\x1b[31m\x1b[1m🔥 INTERESTING FINDINGS (depth 1 & 2)\x1b[0m")
print("\x1b[2m──────────────────────────────────────────────────\x1b[0m")

all_findings = [
    # Depth 1 findings (discovered inside found directories)
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36madmin/users/\x1b[0m", "\x1b[2m(4.5KB) — User Management\x1b[0m \x1b[31m🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36madmin/logs/\x1b[0m", "\x1b[2m(12.1KB) — Access Logs\x1b[0m \x1b[31m🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36mapi/v1/users\x1b[0m", "\x1b[2m(2.3KB) — User API\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36mapi/v1/admin\x1b[0m", "\x1b[2m(1.8KB) — Admin API\x1b[0m \x1b[31m🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36mbackup/db.sql\x1b[0m", "\x1b[2m(45.3KB)\x1b[0m \x1b[31m🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36mbackup/.env\x1b[0m", "\x1b[2m(0.5KB)\x1b[0m \x1b[31m🔥🔥🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36mblog/wp-admin/\x1b[0m", "\x1b[2m(6.7KB) — WordPress Login\x1b[0m"),
    ("\x1b[31m\x1b[1m403\x1b[0m", "\x1b[2m(d1)\x1b[0m \x1b[36madmin/.htaccess\x1b[0m", "\x1b[2m(0B)\x1b[0m"),
    # Depth 2 findings
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d2)\x1b[0m \x1b[36madmin/users/export.csv\x1b[0m", "\x1b[2m(28.5KB) — User Data Export\x1b[0m \x1b[31m🔥🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d2)\x1b[0m \x1b[36madmin/logs/access.log\x1b[0m", "\x1b[2m(156.2KB)\x1b[0m \x1b[31m🔥\x1b[0m"),
    ("\x1b[32m\x1b[1m200\x1b[0m", "\x1b[2m(d2)\x1b[0m \x1b[36madmin/logs/error.log\x1b[0m", "\x1b[2m(23.1KB)\x1b[0m"),
]

for status, path, rest in all_findings:
    print(f"  🟢 {status} {path} {rest}")
    sys.stdout.flush()
    time.sleep(0.12)

time.sleep(0.5)

# Summary
print()
print("\x1b[2m🔁 depth 0: 12 | depth 1: 8 | depth 2: 3\x1b[0m")
print()

print("\x1b[36m╭───────────────────────── 📊 Scan Summary ──────────────────────────╮\x1b[0m")
print("\x1b[36m│\x1b[0m Target    \x1b[36m\x1b[1mhttps://target.example.com\x1b[0m\x1b[36m                                      │\x1b[0m")
print("\x1b[36m│\x1b[0m Scanned   \x1b[1m1862\x1b[0m paths                                              \x1b[36m│\x1b[0m")
print("\x1b[36m│\x1b[0m Found     \x1b[32m23\x1b[0m matches                                              \x1b[36m│\x1b[0m")
print("\x1b[36m│\x1b[0m Interesting  \x1b[31m\x1b[1m11\x1b[0m                                                    \x1b[36m│\x1b[0m")
print("\x1b[36m│\x1b[0m Breakdown \x1b[32m200: 15\x1b[0m | \x1b[33m301: 4\x1b[0m | \x1b[31m403: 3\x1b[0m | \x1b[31m405: 1\x1b[0m                     \x1b[36m│\x1b[0m")
print("\x1b[36m│\x1b[0m Recursion \x1b[2m4 dirs scanned at depth 1, 2 at depth 2\x1b[0m              \x1b[36m│\x1b[0m")
print("\x1b[36m│\x1b[0m Errors    0                                                       \x1b[36m│\x1b[0m")
print("\x1b[36m│\x1b[0m Duration  \x1b[36m8.4s\x1b[0m                                                    \x1b[36m│\x1b[0m")
print("\x1b[36m╰──────────────────────────────────────────────────────────────────────╯\x1b[0m")

PYEOF
