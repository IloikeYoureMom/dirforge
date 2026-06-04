#  DirForge — Web Directory & Resource Brute-Forcer

> **Find what's hidden.** High-speed web directory enumeration that brute-forces hidden paths, admin panels, config files, backups, and sensitive resources on target websites.

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-00FF00?style=for-the-badge)]()
[![Version](https://img.shields.io/badge/Version-1.0.0-8B5CF6?style=for-the-badge)]()
[![Threads](https://img.shields.io/badge/Threads-Multi-3B82F6?style=for-the-badge)]()
[![CLI](https://img.shields.io/badge/CLI-Rich%20Powered-FF6B6B?style=for-the-badge)]()

---

##  **Live Demo**

[![asciicast](https://img.shields.io/badge/asciinema-Recording-00FF00?style=for-the-badge&logo=asciinema)](https://asciinema.org/a/akHL6w2kB6uZt3yC)

> Click the badge above to watch the **recursive scanning demo** on asciinema! Shows DirForge crawling a target, discovering 4 directories, and recursively scanning each one to depth 2 — finding config leaks, database backups, exposed credentials, and more.

###  Recursive Scanning in Action

```
$ python -m dirforge https://target.example.com -r --max-depth 3


        Web Directory & Resource Brute-Forcer v1.0.0
                                      by godes

 Loaded 834 unique paths (built-in)

────────────────────────  Target: https://target.example.com ────────────────────────
Threads: 20 | Paths: 931 | Started: 14:15:22

 Recursive mode: depth 3 (up to ~2793 paths total)

━━━━━━━━━━━━━ 100% · found: 12 dirs

━━━━━━━━━━━━━ 100% · dirs: admin/, api/, backup/, blog/

 INTERESTING FINDINGS
──────────────────────────────────────────────────
   200 admin/                          (8.2KB) — Admin Dashboard
   200 api/                            (3.1KB) — API Root
   200 backup/                         (15.4KB) — Directory listing
   301 blog/                           → https://target.example.com/blog/
   403 .git/config                     (0B) 
   403 wp-admin/                       (0B)
   200 .s3/credentials                 (0.3KB) 
   200 config.php                      (0.8KB) 

 INTERESTING FINDINGS (recursive)
──────────────────────────────────────────────────
   200 (d1) admin/users/               (4.5KB) — User Management 
   200 (d1) admin/logs/                (12.1KB) — Access Logs 
   200 (d1) api/v1/admin               (1.8KB) — Admin API 
   200 (d1) backup/db.sql              (45.3KB) 
   200 (d1) backup/.env                (0.5KB) 
   200 (d1) blog/wp-admin/             (6.7KB) — WordPress Login
   200 (d2) admin/users/export.csv     (28.5KB) — User Data Export 
   200 (d2) admin/logs/access.log      (156.2KB) 

╭─────────────────────────  Scan Summary ──────────────────────────╮
│ Target    https://target.example.com                              │
│ Scanned   1862 paths                                              │
│ Found     23 matches                                              │
│ Interesting  11                                                   │
│ Breakdown 200: 15 | 301: 4 | 403: 3 | 405: 1                     │
│ Recursion 4 dirs at depth 1, 2 at depth 2                        │
│ Errors    0                                                       │
│ Duration  8.4s                                                    │
╰───────────────────────────────────────────────────────────────────╯
```

Key things to notice in the demo:
- **`(d1)`, `(d2)`** — depth tags show which recursion level each finding came from
- Root scan found 4 directories: `admin/`, `api/`, `backup/`, `blog/`
- Depth 1 discovered config leaks, DB dumps, `.env` files inside those directories
- Depth 2 found user data exports and access logs inside `admin/users/` and `admin/logs/`
- Each level only scans directories — no wasted requests

---

##  **Features**

| Feature | Description |
|---------|-------------|
|  **Multi-Threaded** | Configurable thread pool (up to 50 concurrent requests) |
|  **Rich Terminal UI** | Color-coded status codes, progress bars, live stats |
|  **Interesting Detection** | Auto-marks findings with sensitive paths/keywords |
|  **Built-in Wordlist** | 834 unique paths covering 15 categories — admin, APIs, configs, cloud infra, CI/CD, monitoring, secrets, and more |
|  **Extension Brute-Force** | Auto-appends extensions like `.php`, `.asp`, `.html` |
|  **Status Code Filtering** | Show only codes you care about (200, 301, 403, etc.) |
|  **Recursive Scanning** | Auto-crawl discovered directories up to configurable depth |
|  **Stealth Mode** | Configurable delay + jitter between requests to avoid WAF/rate limits |
|  **Auto-Retry** | Exponential backoff on 429/503 responses — retries with growing delays |
|  **Multi-Format Reports** | HTML, JSON, CSV, XML — auto-detected from file extension |
|  **Smart Detection** | Title extraction, redirect tracking, technology hints |

---

##  **Installation**

```bash
# Clone the repository
git clone https://github.com/godes/dirforge.git
cd dirforge

# Install dependencies (only 1 package!)
pip install -r requirements.txt

# Or install as a package
pip install -e .
```

**Dependencies:** `rich` (beautiful terminal UI) — that's it!

---

##  **Usage**

```bash
# Basic scan (default: 20 threads, built-in wordlist)
python -m dirforge https://example.com

# Scan with custom thread count and extensions
python -m dirforge example.com -t 50 -e .php,.asp,.html,.txt

# Recursively scan discovered directories (depth 2 = scan + 1 level deep)
python -m dirforge https://example.com --recursive

# Recursive scan with custom depth (3 levels deep)
python -m dirforge https://example.com -r --max-depth 3

# Use your own custom wordlist file
python -m dirforge https://example.com -w /path/to/wordlist.txt

# Generate HTML report
python -m dirforge https://example.com -o report.html

# Show only specific status codes
python -m dirforge https://example.com -s 200,301,403

# Capture redirects instead of following them
python -m dirforge https://example.com --follow-redirects

# Stealth mode: slow down requests to avoid rate limits
python -m dirforge https://example.com --delay 1.5 --jitter 0.5

# Aggressive stealth: 1 request every 2-4 seconds
python -m dirforge https://example.com -t 5 --delay 2.0 --jitter 2.0

# Fast scan with aggressive timeout
python -m dirforge https://example.com -t 50 --timeout 3
```

---

##  **CLI Reference**

```
Usage: dirforge [target] [options]

Positional:
  target                  Target URL or domain

Options:
  -t, --threads INT      Threads (default: 20, max: 50)
  --timeout FLOAT        Request timeout in seconds (default: 5)
  -e, --extension STR    Extensions: .php,.asp,.html
  -s, --show STR         Status codes to show (default: 200,301,302...)
  -o, --output FILE      Save report (.html / .json / .csv / .xml — detected from extension)
  -w, --wordlist FILE    Custom wordlist file (one path per line, # for comments)
  -r, --recursive        Recursively scan discovered directories
  --max-depth INT        Max recursion depth (default: 2, requires -r)
  -d, --delay FLOAT      Delay in seconds between requests (stealth mode)
  --jitter FLOAT         Random jitter added to delay (default: 0.5s)
  --max-retries INT      Max retries on 429/503 with exponential backoff (default: 3)
  -p, --progress-interval FLOAT  Progress bar update interval (default: 0.1s, increase for stealth)
  --follow-redirects     Follow redirects (default: capture them)
  -ua, --user-agent STR  Custom User-Agent
  -v, --version          Show version
  -h, --help             Show help

Examples:
  dirforge https://target.com
  dirforge target.com -t 50 -e .php,.html -o scan.html
  dirforge https://target.com -w ./my-paths.txt -s 200,403,500
  dirforge https://target.com -w ~/SecLists/Discovery/Web-Content/common.txt
  dirforge https://target.com -r --max-depth 2     # Recursive scan
  dirforge https://target.com -d 1.5 --jitter 0.5            # Stealth mode
  dirforge https://target.com -d 2.0 -p 2                    # Stealth + reduced terminal spam
  dirforge https://target.com --max-retries 5                 # 5 retries on 429/503
  dirforge https://target.com --max-retries 0                 # Disable auto-retry entirely
  dirforge https://target.com -o results.json                 # JSON export
  dirforge https://target.com -o results.csv                  # CSV export
  dirforge https://target.com -o results.xml                  # XML export
```

---

##  **Project Structure**

```
dirforge/
├── dirforge/
│   ├── __init__.py     # Package info
│   ├── __main__.py     # CLI entry point (+ custom wordlist loading)
│   ├── cli.py          # Rich-powered terminal UI
│   ├── scanner.py      # Multi-threaded scanning engine
│   ├── report.py       # HTML report generator
│   └── wordlist.py     # 834 built-in paths + file loader
├── requirements.txt    # rich
├── setup.py            # Install script
├── README.md           # This file
└── LICENSE             # MIT License
```

---

##  **Wordlist Categories**

| Category | Paths | Examples |
|----------|-------|---------|
|  Root files | 100+ | `.env`, `robots.txt`, `sitemap.xml` |
|  Admin panels | 40+ | `/admin/`, `/dashboard/`, `/cpanel/` |
|  API endpoints | 40+ | `/api/v1/`, `/graphql`, `/swagger/` |
|  Config files | 40+ | `config.php`, `wp-config.php`, `web.config` |
|  Version control | 40+ | `.git/config`, `.svn/`, `Jenkinsfile` |
|  Backups & dumps | 40+ | `dump.sql`, `backup.zip`, `*.bak` |
|  CMS paths | 100+ | `wp-admin/`, `administrator/`, `artisan` |
|  Debug & dev | 30+ | `phpinfo.php`, `debug/`, `error_log` |
|  Enterprise | 40+ | `owa/`, `exchange/`, `actuator/` |
|  Web servers | 20+ | `server-status`, `manager/html` |
|  Cloud infra | 30+ | `.aws/`, `.azure/`, `kubeconfig` |
|  CI/CD & DevOps | 30+ | `jenkins/`, `sonarqube/`, `argocd/` |
|  Monitoring | 30+ | `grafana/`, `prometheus/`, `kibana/` |
|  Secrets & creds | 30+ | `.ssh/`, `secrets/`, `credentials/` |
|  Bug bounty | 20+ | `security.txt`, `vdp/`, `pentest/` |

---

##  **Status Code Color Reference**

| Status | Meaning | Color |
|--------|---------|-------|
| `200` | OK — Found! |  Green |
| `301/302` | Redirect |  Yellow |
| `401/403` | Unauthorized/Forbidden |  Red |
| `405` | Method Not Allowed |  Red |
| `429` | Rate Limited |  Yellow |
| `500+` | Server Error |  Red |

---

##  **Disclaimer**

> For **authorized security testing and educational purposes only.** The author is not responsible for any misuse. Always obtain explicit permission before scanning targets. Directory brute-forcing can trigger rate limits, WAF blocks, and IDS alerts. Use responsibly.

---

##  **License**

[MIT License](LICENSE) — do what you want, just don't blame me.

---

<div align="center">

*Built by [godes](https://github.com/godes)*

</div>
