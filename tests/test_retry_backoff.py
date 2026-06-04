"""Unit tests for DirForge's auto-retry with exponential backoff on 429/503."""

import io
import time
import random
import unittest
from unittest.mock import patch, MagicMock, call
from urllib.error import HTTPError, URLError

# Ensure the package is importable
import sys
sys.path.insert(0, "dirforge")

from dirforge.scanner import DirForgeScanner, ScanResult


def _make_http_error(code: int, url: str = "http://example.com/admin") -> HTTPError:
    """Helper to construct an HTTPError with the given status code."""
    fp = io.BytesIO(b"")
    return HTTPError(url, code, f"Error {code}", {}, fp)


def _make_mock_response(status: int, body: bytes = b"OK", headers: dict = None):
    """Helper to create a mock response object like urllib.request.urlopen returns."""
    resp = MagicMock()
    resp.status = status
    resp.read.return_value = body
    resp.headers = headers or {"Content-Type": "text/html", "Server": "test"}
    return resp


class TestRetryBackoff(unittest.TestCase):
    """Tests for the auto-retry with exponential backoff logic in _scan_single."""

    def setUp(self):
        self.sleep_patch = patch("time.sleep")
        self.mock_sleep = self.sleep_patch.start()
        self.scanner = DirForgeScanner(
            target="http://example.com",
            wordlist=["admin/", "api/"],
            threads=1,
            timeout=2,
            follow_redirects=False,
            max_retries=3,
        )
        # Reset counters
        self.scanner.results = []
        self.scanner.errors = []
        self.scanner.retries = 0
        self.scanner.scanned = 0

    def tearDown(self):
        self.sleep_patch.stop()

    # ── Basic retry behavior ──────────────────────────────────────────

    @patch("urllib.request.build_opener")
    def test_retries_on_429(self, mock_build_opener):
        """Should retry when getting 429 Too Many Requests, and succeed on nth try."""
        mock_resp = _make_mock_response(200, b"<html><title>Admin</title></html>", {"Content-Type": "text/html"})
        mock_opener = MagicMock()
        # Fail twice with 429, succeed on 3rd call
        mock_opener.open.side_effect = [
            _make_http_error(429),
            _make_http_error(429),
            mock_resp,
        ]
        mock_build_opener.return_value = mock_opener

        result = self.scanner._scan_single("admin/")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.path, "admin/")
        self.assertEqual(self.scanner.retries, 2)
        # Should have attempted exactly 3 times
        self.assertEqual(mock_opener.open.call_count, 3)

    @patch("urllib.request.build_opener")
    def test_retries_on_503(self, mock_build_opener):
        """Should retry when getting 503 Service Unavailable."""
        mock_resp = _make_mock_response(200, b"OK")
        mock_opener = MagicMock()
        mock_opener.open.side_effect = [
            _make_http_error(503),
            _make_http_error(503),
            mock_resp,
        ]
        mock_build_opener.return_value = mock_opener

        result = self.scanner._scan_single("api/")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.scanner.retries, 2)

    @patch("urllib.request.build_opener")
    def test_does_not_retry_on_403(self, mock_build_opener):
        """Should NOT retry on 403 Forbidden — only 429/503 trigger retries."""
        mock_opener = MagicMock()
        mock_opener.open.side_effect = _make_http_error(403)
        mock_build_opener.return_value = mock_opener

        result = self.scanner._scan_single("admin/")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 403)
        self.assertEqual(self.scanner.retries, 0)
        # Only 1 call — no retry
        self.assertEqual(mock_opener.open.call_count, 1)

    @patch("urllib.request.build_opener")
    def test_does_not_retry_on_500(self, mock_build_opener):
        """Should NOT retry on 500 Internal Server Error — only 429/503."""
        mock_opener = MagicMock()
        mock_opener.open.side_effect = _make_http_error(500)
        mock_build_opener.return_value = mock_opener

        result = self.scanner._scan_single("admin/")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 500)
        self.assertEqual(self.scanner.retries, 0)
        self.assertEqual(mock_opener.open.call_count, 1)

    # ── max_retries=0 disables retry ──────────────────────────────────

    @patch("urllib.request.build_opener")
    def test_no_retry_when_max_retries_zero(self, mock_build_opener):
        """With max_retries=0, 429 should be treated as a normal error and NOT retried."""
        with patch("time.sleep"):
            scanner = DirForgeScanner(
                target="http://example.com",
                wordlist=["admin/"],
                threads=1,
                timeout=2,
                follow_redirects=False,
                max_retries=0,
            )
        mock_opener = MagicMock()
        mock_opener.open.side_effect = _make_http_error(429)
        mock_build_opener.return_value = mock_opener

        result = scanner._scan_single("admin/")

        # 429 is not in default show_status, so should return None
        self.assertIsNone(result)
        self.assertEqual(scanner.retries, 0)
        self.assertEqual(mock_opener.open.call_count, 1)

    @patch("urllib.request.build_opener")
    def test_no_retry_when_max_retries_zero_show_429(self, mock_build_opener):
        """With max_retries=0 but 429 in show_status, should return the 429 result."""
        with patch("time.sleep"):
            scanner = DirForgeScanner(
                target="http://example.com",
                wordlist=["admin/"],
                threads=1,
                timeout=2,
                follow_redirects=False,
                max_retries=0,
                show_status=[200, 429],
            )
        mock_opener = MagicMock()
        mock_opener.open.side_effect = _make_http_error(429)
        mock_build_opener.return_value = mock_opener

        result = scanner._scan_single("admin/")

        # 429 is in show_status, so should return the result without retrying
        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 429)
        self.assertEqual(scanner.retries, 0)
        self.assertEqual(mock_opener.open.call_count, 1)

    # ── Retry exhaustion ─────────────────────────────────────────────

    @patch("urllib.request.build_opener")
    def test_exhaust_retries_returns_none(self, mock_build_opener):
        """After exhausting all retries, if 429 is not in show_status, return None."""
        mock_opener = MagicMock()
        mock_opener.open.side_effect = _make_http_error(429)
        mock_build_opener.return_value = mock_opener

        result = self.scanner._scan_single("admin/")

        self.assertIsNone(result)
        self.assertEqual(self.scanner.retries, 3)
        self.assertEqual(mock_opener.open.call_count, 4)  # 1 initial + 3 retries

    @patch("urllib.request.build_opener")
    def test_exhaust_retries_with_show_429(self, mock_build_opener):
        """After exhausting retries, if 429 is in show_status, return the final 429 result."""
        scanner = DirForgeScanner(
            target="http://example.com",
            wordlist=["admin/"],
            threads=1,
            timeout=2,
            follow_redirects=False,
            max_retries=3,
            show_status=[200, 429],
        )
        mock_opener = MagicMock()
        mock_opener.open.side_effect = _make_http_error(429)
        mock_build_opener.return_value = mock_opener

        result = scanner._scan_single("admin/")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 429)
        self.assertEqual(scanner.retries, 3)
        self.assertEqual(mock_opener.open.call_count, 4)

    # ── Success on first try (no retry needed) ────────────────────────

    @patch("urllib.request.build_opener")
    def test_success_first_try(self, mock_build_opener):
        """When the request succeeds on the first try, no retries should occur."""
        mock_resp = _make_mock_response(200, b"<html><title>Dashboard</title></html>")
        mock_opener = MagicMock()
        mock_opener.open.return_value = mock_resp
        mock_build_opener.return_value = mock_opener

        result = self.scanner._scan_single("admin/")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.title, "Dashboard")
        self.assertEqual(self.scanner.retries, 0)
        self.assertEqual(mock_opener.open.call_count, 1)

    # ── Exponential backoff formula ───────────────────────────────────

    @patch("urllib.request.build_opener")
    @patch("random.uniform")
    def test_exponential_backoff_formula(self, mock_uniform, mock_build_opener):
        """Verify the backoff values follow 2^attempt + random(0,1)."""
        mock_uniform.return_value = 0.5  # Fixed jitter for deterministic test
        mock_opener = MagicMock()
        # 429 on all 4 attempts
        mock_opener.open.side_effect = _make_http_error(429)
        mock_build_opener.return_value = mock_opener

        with patch("time.sleep") as mock_sleep:
            self.scanner._scan_single("admin/")

            # With max_retries=3, we should have 3 retries (attempt 0, 1, 2)
            # Backoff: 2^0 + 0.5 = 1.5, 2^1 + 0.5 = 2.5, 2^2 + 0.5 = 4.5
            self.assertEqual(mock_sleep.call_count, 3)
            expected_calls = [
                call(2**0 + 0.5),  # 1.5
                call(2**1 + 0.5),  # 2.5
                call(2**2 + 0.5),  # 4.5
            ]
            mock_sleep.assert_has_calls(expected_calls)

    @patch("urllib.request.build_opener")
    def test_backoff_increases_with_each_retry(self, mock_build_opener):
        """Backoff should increase with each retry attempt (not decrease)."""
        with patch("time.sleep") as mock_sleep:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = _make_http_error(429)
            mock_build_opener.return_value = mock_opener

            self.scanner._scan_single("admin/")

            sleep_times = [c.args[0] for c in mock_sleep.call_args_list]
            self.assertEqual(len(sleep_times), 3)
            # Each subsequent backoff should be larger than the previous
            self.assertGreater(sleep_times[1], sleep_times[0])
            self.assertGreater(sleep_times[2], sleep_times[1])

    # ── Retry count accuracy ─────────────────────────────────────────

    @patch("urllib.request.build_opener")
    def test_retry_counter_accuracy(self, mock_build_opener):
        """retries counter should equal number of retries performed."""
        with patch("time.sleep"):
            mock_opener = MagicMock()
            # 429 on first 2 calls, success on 3rd
            mock_resp = _make_mock_response(200, b"OK")
            mock_opener.open.side_effect = [
                _make_http_error(429),
                _make_http_error(429),
                _make_http_error(429),
                mock_resp,
            ]
            mock_build_opener.return_value = mock_opener

            self.scanner.max_retries = 5  # More than we need
            result = self.scanner._scan_single("admin/")

            self.assertIsNotNone(result)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(self.scanner.retries, 3)

    @patch("urllib.request.build_opener")
    def test_retry_counter_zero_on_success(self, mock_build_opener):
        """When request succeeds immediately, retries should be 0."""
        mock_resp = _make_mock_response(200, b"OK")
        mock_opener = MagicMock()
        mock_opener.open.return_value = mock_resp
        mock_build_opener.return_value = mock_opener

        self.scanner._scan_single("admin/")

        self.assertEqual(self.scanner.retries, 0)

    # ─── max_retries param validation ─────────────────────────────────

    def test_max_retries_clamped_to_non_negative(self):
        """max_retries should be clamped to 0 minimum."""
        scanner = DirForgeScanner(
            target="http://example.com",
            wordlist=["test"],
            threads=1,
            timeout=2,
            max_retries=-5,
        )
        self.assertEqual(scanner.max_retries, 0)

        scanner2 = DirForgeScanner(
            target="http://example.com",
            wordlist=["test"],
            threads=1,
            timeout=2,
            max_retries=7,
        )
        self.assertEqual(scanner2.max_retries, 7)

    # ── URL / Connection errors (not retried) ─────────────────────────

    @patch("urllib.request.build_opener")
    def test_connection_error_not_retried(self, mock_build_opener):
        """URLError (connection errors) should NOT trigger retries."""
        mock_opener = MagicMock()
        mock_opener.open.side_effect = URLError("Connection refused")
        mock_build_opener.return_value = mock_opener

        result = self.scanner._scan_single("admin/")

        self.assertIsNone(result)
        self.assertEqual(self.scanner.retries, 0)
        self.assertEqual(mock_opener.open.call_count, 1)

    # ── Mix of 429 and other errors ───────────────────────────────────

    @patch("urllib.request.build_opener")
    def test_mixed_errors_retries_only_429_503(self, mock_build_opener):
        """Only 429/503 should be retried; other HTTPErrors should be returned immediately."""
        mock_opener = MagicMock()
        mock_opener.open.side_effect = [
            _make_http_error(429),  # retry
            _make_http_error(403),  # NOT retried — return as result
        ]
        mock_build_opener.return_value = mock_opener

        with patch("time.sleep"):
            result = self.scanner._scan_single("admin/")

        # 403 is in show_status, so it should be returned
        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 403)
        self.assertEqual(self.scanner.retries, 1)
        self.assertEqual(mock_opener.open.call_count, 2)

    # ── follow_redirects=True path ────────────────────────────────────

    @patch("urllib.request.urlopen")
    def test_retry_with_follow_redirects(self, mock_urlopen):
        """Retry should also work when follow_redirects=True (uses urlopen directly)."""
        scanner = DirForgeScanner(
            target="http://example.com",
            wordlist=["admin/"],
            threads=1,
            timeout=2,
            follow_redirects=True,  # Uses urlopen directly instead of build_opener
            max_retries=2,
        )
        mock_resp = _make_mock_response(200, b"OK")
        mock_urlopen.side_effect = [
            _make_http_error(503),
            _make_http_error(503),
            mock_resp,
        ]

        with patch("time.sleep"):
            result = scanner._scan_single("admin/")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(scanner.retries, 2)
        self.assertEqual(mock_urlopen.call_count, 3)


class TestExponentialBackoffIntegration(unittest.TestCase):
    """Integration-style tests for the backoff behavior."""

    @patch("urllib.request.build_opener")
    @patch("random.uniform")
    def test_retry_backoff_time(self, mock_uniform, mock_build_opener):
        """Retries with backoff should sleep the expected total time."""
        mock_uniform.return_value = 0.5  # deterministic jitter
        mock_opener = MagicMock()
        mock_opener.open.side_effect = _make_http_error(429)
        mock_build_opener.return_value = mock_opener

        scanner = DirForgeScanner(
            target="http://example.com",
            wordlist=["admin/"],
            threads=1,
            timeout=2,
            follow_redirects=False,
            max_retries=2,
        )
        scanner.retries = 0
        scanner.errors = []

        with patch("time.sleep") as mock_sleep:
            start = time.time()
            scanner._scan_single("admin/")
            elapsed = time.time() - start

        # Should have been nearly instant (< 0.1s) since sleep is mocked
        self.assertLess(elapsed, 0.5)
        self.assertEqual(scanner.retries, 2)
        # Backoff: 2^0 + 0.5 = 1.5, 2^1 + 0.5 = 2.5 = 4.0 total
        total_backoff = sum(c.args[0] for c in mock_sleep.call_args_list)
        self.assertAlmostEqual(total_backoff, 4.0, places=1)


if __name__ == "__main__":
    unittest.main()
