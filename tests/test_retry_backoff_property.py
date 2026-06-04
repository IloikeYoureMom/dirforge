"""Property-based tests for DirForge's retry/backoff logic using Hypothesis."""

import io
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError, URLError

from hypothesis import given, settings, strategies as st

import sys
sys.path.insert(0, "dirforge")

from dirforge.scanner import DirForgeScanner


# ── Helpers ────────────────────────────────────────────────────────────

def _make_http_error(code: int, url: str = "http://example.com/test") -> HTTPError:
    """Helper to construct an HTTPError with the given status code."""
    fp = io.BytesIO(b"")
    return HTTPError(url, code, f"Error {code}", {}, fp)


def _make_mock_response(body: bytes = b"OK", headers: dict = None):
    """Helper to create a mock response object like urllib.request.urlopen returns."""
    resp = MagicMock()
    resp.status = 200
    resp.read.return_value = body
    resp.headers = headers or {"Content-Type": "text/html", "Server": "test"}
    return resp


# ── Strategies ─────────────────────────────────────────────────────────

# HTTP error status codes the scanner can encounter
retryable_status = st.sampled_from([429, 503])
non_retryable_status = st.sampled_from([403, 404, 405, 500])
all_http_error_status = st.sampled_from([429, 503, 403, 404, 405, 500])

# A sequence of statuses representing what the scanner encounters on each HTTP call
# Each call returns either a success (200) or an HTTPError with a status code
status_sequence = st.lists(
    all_http_error_status,
    min_size=1,
    max_size=8,
)


def _expected_retries(statuses: list[int], max_retries: int) -> int:
    """Compute expected retry count from a status sequence and max_retries."""
    count = 0
    for s in statuses:
        if s in (429, 503) and count < max_retries:
            count += 1
        else:
            break
    return count


def _build_side_effect(statuses: list[int], max_retries: int = 0):
    """Build a side_effect list from a status sequence.
    
    Each 200 maps to a mock response; each other status maps to an HTTPError.
    
    Pads with non-retryable 500 errors to ensure at least max_retries + 1
    entries — the scanner's loop runs max_retries + 1 times and
    exhausting side_effect mid-loop would raise StopIteration.
    """
    effects = []
    for s in statuses:
        if s == 200:
            effects.append(_make_mock_response())
        else:
            effects.append(_make_http_error(s))
    # Pad with a terminal non-retryable error to cover scanner's full loop
    while len(effects) < max_retries + 1:
        effects.append(_make_http_error(500))
    return effects


# ── Property Tests ─────────────────────────────────────────────────────


class TestRetryBackoffProperties:
    """Property-based tests for retry/backoff invariants."""

    def _make_scanner(self, max_retries, show_429=False, delay=0):
        """Create a scanner with clean counters for testing."""
        show_status = [200, 301, 302, 403, 404, 405, 500]
        if show_429:
            show_status.append(429)

        scanner = DirForgeScanner(
            target="http://example.com",
            wordlist=["test"],
            threads=1,
            timeout=2,
            max_retries=max_retries,
            delay=delay,
            show_status=show_status,
        )
        scanner.results = []
        scanner.errors = []
        scanner.retries = 0
        scanner.scanned = 0
        return scanner

    # ── Core invariant: retry count ───────────────────────────────────

    @given(
        max_retries=st.integers(min_value=0, max_value=5),
        statuses=status_sequence,
    )
    @settings(max_examples=75)
    def test_retry_count_matches_consecutive_retryable_prefix(
        self, max_retries, statuses
    ):
        """retries counter should equal the number of leading 429/503 statuses capped by max_retries."""
        expected = _expected_retries(statuses, max_retries)
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = _build_side_effect(statuses, max_retries)
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                scanner._scan_single("test")

        assert scanner.retries == expected, (
            f"max_retries={max_retries}, statuses={statuses}: "
            f"expected retries={expected}, got {scanner.retries}"
        )

    # ── Attempt count invariant ───────────────────────────────────────

    @given(
        max_retries=st.integers(min_value=0, max_value=5),
        statuses=status_sequence,
    )
    @settings(max_examples=75)
    def test_attempt_count_equals_one_plus_retries(
        self, max_retries, statuses
    ):
        """Total HTTP calls should be 1 (initial) + number of retries."""
        expected = _expected_retries(statuses, max_retries)
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = _build_side_effect(statuses, max_retries)
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                scanner._scan_single("test")

        expected_calls = expected + 1
        assert mock_opener.open.call_count == expected_calls, (
            f"max_retries={max_retries}, statuses={statuses}: "
            f"expected {expected_calls} calls, got {mock_opener.open.call_count}"
        )

    # ── Non-retryable statuses never trigger retries ──────────────────

    @given(
        max_retries=st.integers(min_value=1, max_value=5),
        non_retryable=non_retryable_status,
    )
    @settings(max_examples=30)
    def test_non_retryable_status_never_triggers_retry(
        self, max_retries, non_retryable
    ):
        """403, 404, 405, 500 should never trigger a retry regardless of max_retries."""
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = [_make_http_error(non_retryable)]
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                scanner._scan_single("test")

        assert scanner.retries == 0
        assert mock_opener.open.call_count == 1

    # ── URLError never triggers retries ──────────────────────────────

    @given(max_retries=st.integers(min_value=0, max_value=5))
    @settings(max_examples=20)
    def test_urlerror_never_triggers_retry(self, max_retries):
        """URLError should never trigger a retry regardless of max_retries."""
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = URLError("Connection refused")
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                result = scanner._scan_single("test")

        assert scanner.retries == 0
        assert mock_opener.open.call_count == 1
        assert result is None

    # ── max_retries upper bound ───────────────────────────────────────

    @given(max_retries=st.integers(min_value=1, max_value=5))
    @settings(max_examples=20)
    def test_never_retries_more_than_max_retries(self, max_retries):
        """Should never retry more than max_retries times even with unlimited 429 errors."""
        effects = [_make_http_error(429)] * (max_retries + 3)
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = effects
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                scanner._scan_single("test")

        assert scanner.retries == max_retries, (
            f"max_retries={max_retries}: expected {max_retries} retries, got {scanner.retries}"
        )
        assert mock_opener.open.call_count == max_retries + 1

    # ── max_retries=0 behaves correctly ───────────────────────────────

    @given(statuses=st.lists(retryable_status, min_size=1, max_size=5))
    @settings(max_examples=20)
    def test_max_retries_zero_never_retries(self, statuses):
        """With max_retries=0, even 429/503 should never trigger retries."""
        scanner = self._make_scanner(max_retries=0)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = [_make_http_error(statuses[0])]
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                scanner._scan_single("test")

        assert scanner.retries == 0
        assert mock_opener.open.call_count == 1

    # ── Backoff formula (2^attempt + jitter) ─────────────────────────

    @given(max_retries=st.integers(min_value=1, max_value=5))
    @settings(max_examples=20)
    def test_backoff_formula(self, max_retries):
        """Backoff times should follow 2^attempt + random.uniform(0,1)."""
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = [_make_http_error(429)] * (max_retries + 1)
            mock_build.return_value = mock_opener
            with patch("random.uniform") as mock_uniform, \
                 patch("time.sleep") as mock_sleep:
                mock_uniform.return_value = 0.5
                scanner._scan_single("test")

        assert mock_sleep.call_count == max_retries
        for attempt in range(max_retries):
            expected = 2**attempt + 0.5
            actual = mock_sleep.call_args_list[attempt][0][0]
            assert abs(actual - expected) < 0.001, (
                f"Attempt {attempt}: expected backoff {expected}, got {actual}"
            )

    # ── Backoff strictly increases ────────────────────────────────────

    @given(
        max_retries=st.integers(min_value=2, max_value=5),
        statuses=status_sequence,
    )
    @settings(max_examples=50)
    def test_backoff_strictly_increases(self, max_retries, statuses):
        """Each retry's backoff should be strictly larger than the previous."""
        expected = _expected_retries(statuses, max_retries)
        if expected < 2:
            return  # monotonic check needs at least 2 retries

        scanner = self._make_scanner(max_retries)

        with patch("random.uniform") as mock_uniform:
            mock_uniform.return_value = 0.5  # deterministic jitter
            with patch("urllib.request.build_opener") as mock_build:
                mock_opener = MagicMock()
                mock_opener.open.side_effect = _build_side_effect(statuses, max_retries)
                mock_build.return_value = mock_opener
                with patch("time.sleep") as mock_sleep:
                    scanner._scan_single("test")

        sleep_times = [c.args[0] for c in mock_sleep.call_args_list]
        for i in range(1, len(sleep_times)):
            assert sleep_times[i] > sleep_times[i - 1], (
                f"Backoff should strictly increase: {sleep_times}"
            )

    # ── Errors list consistency ──────────────────────────────────────

    @given(
        max_retries=st.integers(min_value=0, max_value=5),
        statuses=status_sequence,
    )
    @settings(max_examples=50)
    def test_errors_list_grows_with_each_retry(self, max_retries, statuses):
        """Each retry should add an entry to the errors list with correct structure."""
        expected = _expected_retries(statuses, max_retries)
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = _build_side_effect(statuses, max_retries)
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                scanner._scan_single("test")

        assert len(scanner.errors) == expected

        # Each entry should be a (path, msg) tuple containing "retry"
        for entry in scanner.errors:
            assert isinstance(entry, tuple) and len(entry) == 2
            path, msg = entry
            assert "retry" in msg.lower()

    # ── Errors list for non-retryable statuses ────────────────────────

    @given(
        max_retries=st.integers(min_value=0, max_value=5),
        non_retryable=non_retryable_status,
    )
    @settings(max_examples=20)
    def test_no_errors_for_non_retryable(self, max_retries, non_retryable):
        """Non-retryable HTTP errors should not add entries to the errors list."""
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = [_make_http_error(non_retryable)]
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                scanner._scan_single("test")

        assert len(scanner.errors) == 0

    # ── Success on first try ─────────────────────────────────────────

    @given(max_retries=st.integers(min_value=0, max_value=5))
    @settings(max_examples=20)
    def test_success_first_try(self, max_retries):
        """A successful response on the first try should yield 0 retries."""
        scanner = self._make_scanner(max_retries)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.return_value = _make_mock_response(b"<html><title>OK</title></html>")
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                result = scanner._scan_single("test")

        assert scanner.retries == 0
        assert mock_opener.open.call_count == 1
        assert result is not None
        assert result.status_code == 200

    # ── show_status determines return value on exhaustion ────────────

    @given(max_retries=st.integers(min_value=0, max_value=5))
    @settings(max_examples=20)
    def test_exhaustion_returns_none_if_429_not_in_show_status(self, max_retries):
        """After exhausting retries, 429 is not in show_status → should return None."""
        # Generate enough 429s to exhaust retries
        effects = [_make_http_error(429)] * (max_retries + 1)
        scanner = self._make_scanner(max_retries, show_429=False)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = effects
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                result = scanner._scan_single("test")

        assert scanner.retries == max_retries
        if max_retries > 0:
            assert result is None

    @given(max_retries=st.integers(min_value=0, max_value=5))
    @settings(max_examples=20)
    def test_exhaustion_returns_result_if_429_in_show_status(self, max_retries):
        """After exhausting retries, 429 is in show_status → should return final 429 result."""
        effects = [_make_http_error(429)] * (max_retries + 1)
        scanner = self._make_scanner(max_retries, show_429=True)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = effects
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                result = scanner._scan_single("test")

        assert scanner.retries == max_retries
        if max_retries > 0:
            assert result is not None
            assert result.status_code == 429
        else:
            # max_retries=0 with show_429=True: should return 429 result directly
            assert result is not None
            assert result.status_code == 429

    # ── follow_redirects=True path ────────────────────────────────────

    @given(
        max_retries=st.integers(min_value=2, max_value=4),
        retryable=retryable_status,
    )
    @settings(max_examples=20)
    def test_retry_with_follow_redirects_true(self, max_retries, retryable):
        """Retry logic should work identically with follow_redirects=True (urlopen path)."""
        mock_resp = _make_mock_response(b"OK")
        scanner = self._make_scanner(max_retries)
        scanner.follow_redirects = True

        # Provide exactly max_retries retryable errors, then success
        side_effects = [_make_http_error(retryable)] * 2 + [mock_resp]
        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.side_effect = side_effects
            with patch("time.sleep"):
                result = scanner._scan_single("test")

        assert result is not None
        assert result.status_code == 200
        assert scanner.retries == 2
        assert mock_urlopen.call_count == 3

    # ── Exhaustion with non-retryable status at the end ───────────────

    @given(max_retries=st.integers(min_value=2, max_value=4))
    @settings(max_examples=20)
    def test_retry_then_hit_non_retryable(self, max_retries):
        """After some retries, hitting a non-retryable status should stop and return it."""
        scanner = self._make_scanner(max_retries, show_429=False)

        with patch("urllib.request.build_opener") as mock_build:
            mock_opener = MagicMock()
            mock_opener.open.side_effect = [
                _make_http_error(429),
                _make_http_error(429),
                _make_http_error(403),
            ]
            mock_build.return_value = mock_opener
            with patch("time.sleep"):
                result = scanner._scan_single("test")

        assert scanner.retries == 2
        assert mock_opener.open.call_count == 3
        # 403 is in default show_status, so should return the result
        assert result is not None
        assert result.status_code == 403
