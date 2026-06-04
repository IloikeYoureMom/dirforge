"""
DirForge — Scanner Engine
═════════════════════════
Multi-threaded HTTP scanner with response analysis,
status code filtering, and result collection.
"""

import concurrent.futures
import random
import re
import time
import urllib.request
import urllib.error
import urllib.parse
from typing import Optional
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin


@dataclass
class ScanResult:
    """Result of a single path scan."""
    url: str
    path: str
    status_code: int
    content_length: int
    content_type: str
    title: str = ""
    server: str = ""
    is_redirect: bool = False
    redirect_url: str = ""
    response_time: float = 0.0
    interesting: bool = False
    depth: int = 0
    base_path: str = ""


class DirForgeScanner:
    """Multi-threaded web directory scanner."""

    def __init__(
        self,
        target: str,
        wordlist: list[str],
        threads: int = 20,
        timeout: float = 5.0,
        user_agent: str = "DirForge/1.0",
        follow_redirects: bool = False,
        max_redirects: int = 5,
        show_status: list[int] = None,
        extensions: list[str] = None,
        recursive: bool = False,
        max_depth: int = 2,
        delay: float = 0.0,
        delay_jitter: float = 0.5,
        base_path: str = "",
        max_retries: int = 3,
    ):
        if not target.startswith("http"):
            target = f"https://{target}"
        self.target = target.rstrip("/")
        self.wordlist = wordlist
        self.threads = min(threads, 50)
        self.timeout = timeout
        self.user_agent = user_agent
        self.follow_redirects = follow_redirects
        self.max_redirects = max_redirects
        self.show_status = show_status or [200, 204, 301, 302, 303, 307, 308, 401, 403, 405, 500]
        self.extensions = extensions or []
        self.recursive = recursive
        self.max_depth = max_depth
        self.delay = max(0.0, delay)
        self.delay_jitter = max(0.0, min(delay_jitter, delay * 2))  # cap jitter at 2x delay
        self.max_retries = max(0, max_retries)
        self.base_path = base_path
        self.base_paths = self._build_paths()

        # Results storage
        self.results: list[ScanResult] = []
        self.errors: list[tuple[str, str]] = []
        self.scanned = 0
        self.retries = 0
        self.total = len(self.base_paths)

        # Track directories already scanned (for recursive mode)
        self._scanned_dirs: set[str] = set()

    def _build_paths(self) -> list[str]:
        """Build all path variants from wordlist entries and extensions."""
        paths = []
        seen = set()

        for entry in self.wordlist:
            entry = entry.strip().lstrip("/")

            if not entry:
                continue

            # If entry already ends with /, add as-is
            if entry.endswith("/"):
                if entry not in seen:
                    seen.add(entry)
                    paths.append(entry)
                continue

            # If entry has dots, keep as-is (it's a file)
            if "." in entry:
                if entry not in seen:
                    seen.add(entry)
                    paths.append(entry)
                continue

            # Base path without extension
            if entry not in seen:
                seen.add(entry)
                paths.append(entry)

            # Add with common extensions
            for ext in self.extensions:
                with_ext = f"{entry}{ext}"
                if with_ext not in seen:
                    seen.add(with_ext)
                    paths.append(with_ext)

            # Add trailing slash variant (directory)
            with_slash = f"{entry}/"
            if with_slash not in seen:
                seen.add(with_slash)
                paths.append(with_slash)

        return paths

    def _is_interesting(self, path: str, status: int, length: int, content: str) -> bool:
        """Mark certain findings as 'interesting' for special highlighting."""
        interesting_paths = [
            ".env", ".git", "admin", "config", "backup", "dump",
            "sql", "phpmyadmin", "wp-admin", "shell", "phpinfo",
            "debug", "test", "private", "secret", "confidential",
            "credentials", "password", "key", "token", "api-key",
        ]
        path_lower = path.lower()
        for ip in interesting_paths:
            if ip in path_lower:
                return True

        if status == 200 and length > 500:
            # Check for interesting content keywords
            keywords = ["password", "username", "api_key", "secret", "token",
                       "db_host", "db_user", "db_pass", "config", "admin",
                       "dashboard", "login"]
            content_lower = content.lower()
            for kw in keywords:
                if kw in content_lower:
                    return True

        return False

    def start(self) -> list[ScanResult]:
        """Run the scan with the configured thread pool.
        If recursive mode is enabled, also crawls discovered directories
        up to the configured max depth.
        """
        self.results = []
        self.errors = []
        self.scanned = 0
        self._scanned_dirs = set()

        # Scan root level (depth 0)
        self._scan_base_path("", 0)

        # Recursive scans of discovered directories
        if self.recursive and self.max_depth > 1:
            for depth in range(1, self.max_depth):
                # Find directories discovered at the previous depth
                dirs_to_scan = []
                for r in self.results:
                    if (
                        r.depth == depth - 1
                        and r.path.endswith("/")
                        and r.status_code in (200, 301, 302)
                    ):
                        full_path = r.path
                        if full_path not in self._scanned_dirs:
                            self._scanned_dirs.add(full_path)
                            dirs_to_scan.append(full_path)

                if not dirs_to_scan:
                    break

                for dir_path in dirs_to_scan:
                    self._scan_base_path(dir_path, depth)

        # Sort: by depth, then interesting first, then status, then path
        self.results.sort(key=lambda r: (
            r.depth,
            not r.interesting,
            r.status_code,
            r.path,
        ))

        return self.results

    def _scan_base_path(self, base_path: str, depth: int):
        """Scan all wordlist paths under a given base directory."""
        with ThreadPoolExecutor(max_workers=self.threads) as executor:
            futures = {
                executor.submit(self._scan_single, path, base_path, depth): path
                for path in self.base_paths
            }
            for future in as_completed(futures):
                self.scanned += 1
                result = future.result()
                if result:
                    self.results.append(result)

    def _scan_single(self, path: str, base_path: str = "", depth: int = 0) -> Optional[ScanResult]:
        """Scan a single path under a base path and return the result.
        If delay is configured, sleeps a random amount before the request
        to avoid triggering rate limits / WAF detection.

        Auto-retries on 429 (rate limited) and 503 (service unavailable)
        with exponential backoff up to max_retries times.
        """
        # Stealth delay: random sleep between 0 and delay + jitter
        if self.delay > 0:
            sleep_time = self.delay + random.uniform(0, self.delay_jitter)
            time.sleep(sleep_time)

        full_path = base_path + path
        url = urljoin(self.target + "/", full_path)

        for attempt in range(self.max_retries + 1):
            start = time.time()

            try:
                req = urllib.request.Request(
                    url,
                    method="GET",
                    headers={
                        "User-Agent": self.user_agent,
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "en-US,en;q=0.5",
                    },
                )

                if self.follow_redirects:
                    resp = urllib.request.urlopen(req, timeout=self.timeout)
                else:
                    # Don't follow redirects — capture them
                    class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
                        def redirect_request(self, req, fp, code, msg, headers, newurl):
                            return None

                    opener = urllib.request.build_opener(NoRedirectHandler)
                    resp = opener.open(req, timeout=self.timeout)

                elapsed = time.time() - start
                body = resp.read()
                content = body.decode("utf-8", errors="ignore")
                content_length = len(body)
                status_code = resp.status
                content_type = resp.headers.get("Content-Type", "").split(";")[0]
                server = resp.headers.get("Server", "")
                redirect_url = resp.headers.get("Location", "")

                # Check if it's a redirect
                is_redirect = status_code in (301, 302, 303, 307, 308)

                # Try to extract title
                title = ""
                title_match = re.search(r"<title[^>]*>(.*?)</title>", content, re.IGNORECASE | re.DOTALL)
                if title_match:
                    title = title_match.group(1).strip()[:120]

                # Mark interesting paths
                interesting = self._is_interesting(path, status_code, content_length, content)

                resp.close()
                return ScanResult(
                    url=url,
                    path=full_path,
                    status_code=status_code,
                    content_length=content_length,
                    content_type=content_type,
                    title=title,
                    server=server,
                    is_redirect=is_redirect,
                    redirect_url=redirect_url,
                    response_time=round(elapsed, 3),
                    interesting=interesting,
                    depth=depth,
                    base_path=base_path,
                )

            except urllib.error.HTTPError as e:
                elapsed = time.time() - start
                status = e.code

                # Auto-retry with exponential backoff for rate limits / server overload
                if status in (429, 503) and attempt < self.max_retries:
                    backoff = round((2 ** attempt) + random.uniform(0, 1), 1)
                    self.retries += 1
                    self.errors.append((full_path, f"{status} (retry {attempt+1}/{self.max_retries}, +{backoff:.1f}s)"))
                    time.sleep(backoff)
                    continue

                content_length = 0
                content_type = ""
                server = e.headers.get("Server", "") if e.headers else ""
                redirect_url = e.headers.get("Location", "") if e.headers else ""
                is_redirect = status in (301, 302, 303, 307, 308)

                # Still capture redirects and interesting status codes
                if status in self.show_status or is_redirect:
                    return ScanResult(
                        url=url,
                        path=full_path,
                        status_code=status,
                        content_length=0,
                        content_type=content_type,
                        server=server,
                        is_redirect=is_redirect,
                        redirect_url=redirect_url,
                        response_time=round(elapsed, 3),
                        interesting=self._is_interesting(path, status, 0, ""),
                        depth=depth,
                        base_path=base_path,
                    )
                return None

            except urllib.error.URLError as e:
                self.errors.append((full_path, f"Connection error: {e.reason}"))
                return None

            except Exception as e:
                self.errors.append((full_path, str(e)[:100]))
                return None

        return None
