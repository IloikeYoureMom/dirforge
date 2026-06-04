# Changelog

All notable changes to **DirForge** — Web Directory & Resource Brute-Forcer.

---

## [1.1.0] — 2026-06-02

###  New Features

- **Custom Wordlist (`--wordlist` / `-w`)** — Supply your own wordlist files. Supports `#` comments, blank lines, and automatic deduplication. ([#5])
- **Recursive Scanning (`--recursive` / `-r`)** — Auto-crawl discovered directories up to a configurable depth. Each result is tagged with its depth level `(d1)`, `(d2)`, etc. ([#6])
- **Stealth Mode (`--delay` / `-d` + `--jitter`)** — Configurable delay + random jitter between requests to avoid WAF and rate-limit detection. ([#7])
- **Progress Interval (`--progress-interval` / `-p`)** — Configurable progress bar refresh rate. Auto-adjusts in stealth mode to reduce terminal spam. ([#8])
- **Auto-Retry with Exponential Backoff (`--max-retries`)** — Automatically retries 429 (Rate Limited) and 503 (Service Unavailable) responses with exponential backoff (`2^attempt + random jitter`). Default: 3 retries. ([#9])
- **Retry Stats in Terminal & Reports** — Retry count displayed in the CLI summary table and HTML report stats row when any retries occurred.
- **Multi-Format Report Export** — Export scan results as **JSON** (structured with metadata + results + status breakdown), **CSV** (comment-prefixed header + columnar data), or **XML** (properly escaped XML document). Format auto-detected from file extension (`.json`, `.csv`, `.xml`).

###  Improvements

- **Expanded Wordlist** — Built-in wordlist grew from **494 → 834 unique paths** (+69%). New categories: cloud infrastructure (AWS/Azure/GCP), CI/CD (Jenkins/GitLab/SonarQube), monitoring (Grafana/Prometheus/Kibana), GraphQL, secrets & credentials, Kubernetes, bug bounty, SSO, and webhooks. ([#4])
- **HTML Report Upgrades** — Retry stats card now shown in report header when retries occurred.
- **Cleaner Codebase** — Removed dead `_scan_single` method (pre-recursive-fixup leftover).

###  Testing

- **18 Unit Tests** — Dedicated test suite (`tests/test_retry_backoff.py`) covering retry/backoff logic with fully mocked HTTP, verifying exponential backoff formula, retry exhaustion, status-code-specific retry behavior, and edge cases.

###  Version

- Bumped from `1.0.0` → `1.1.0`

---

## [1.0.0] — 2026-06-01

###  Initial Release

- Multi-threaded web directory scanner (up to 50 threads)
- Color-coded Rich terminal UI with live progress bars
- 494 built-in paths across 10 categories
- Extension brute-forcing (`.php`, `.asp`, `.html`, etc.)
- Status code filtering (200, 301, 403, etc.)
- Redirect capture without following
- Interesting finding auto-detection
- Dark-themed HTML report generation
- Clickable expandable result details in reports
- 429/503 status code detection and display
- Custom User-Agent support
- Wordlist path deduplication
- Graceful error handling for connection timeouts

---

[#4]: https://github.com/godes/dirforge/issues/4
[#5]: https://github.com/godes/dirforge/issues/5
[#6]: https://github.com/godes/dirforge/issues/6
[#7]: https://github.com/godes/dirforge/issues/7
[#8]: https://github.com/godes/dirforge/issues/8
[#9]: https://github.com/godes/dirforge/issues/9

---

*The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).*
