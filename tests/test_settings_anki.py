"""Milestone 1: settings.start_anki.

Written before the implementation. The clock and the launcher are injected so
these tests never launch Anki and never actually wait.

Covers the plan's risk note: on a non-macOS platform Start Anki must fail with
a clear message rather than hang.
"""

from __future__ import annotations

import pytest

from flashcards import settings
from flashcards.anki import AnkiConnectError
from flashcards.settings import SettingsError, start_anki


class FakePing:
    """Raises for the first `fail_times` calls, then reports Anki reachable."""

    def __init__(self, fail_times: int):
        self.fail_times = fail_times
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise AnkiConnectError("Cannot reach AnkiConnect at http://fake")
        return 6


class FakeClock:
    """Virtual time: sleeping advances the clock instead of blocking."""

    def __init__(self):
        self.t = 0.0

    def sleep(self, seconds: float) -> None:
        self.t += seconds

    def monotonic(self) -> float:
        return self.t


def make_launcher(record: list[str], error: Exception | None = None):
    def launcher():
        record.append("launched")
        if error is not None:
            raise error
    return launcher


def test_already_running_returns_ok_without_launching():
    record: list[str] = []
    clock = FakeClock()

    result = start_anki(ping=FakePing(0), launcher=make_launcher(record),
                        sleep=clock.sleep, monotonic=clock.monotonic)

    assert result.ok is True
    assert result.launched is False
    assert record == []
    assert clock.t == 0.0, "no waiting when Anki already answers"


def test_launches_and_waits_until_anki_answers():
    record: list[str] = []
    clock = FakeClock()
    ping = FakePing(3)

    result = start_anki(ping=ping, launcher=make_launcher(record),
                        interval=0.5, timeout=60,
                        sleep=clock.sleep, monotonic=clock.monotonic)

    assert result.ok is True
    assert result.launched is True
    assert record == ["launched"], "the launcher runs exactly once"
    assert ping.calls == 4


def test_times_out_with_a_clear_message():
    clock = FakeClock()

    result = start_anki(ping=FakePing(10_000), launcher=make_launcher([]),
                        interval=0.5, timeout=2.0,
                        sleep=clock.sleep, monotonic=clock.monotonic)

    assert result.ok is False
    assert "timed out" in result.message.lower()
    assert clock.t >= 2.0


def test_timeout_does_not_wait_longer_than_asked():
    clock = FakeClock()

    start_anki(ping=FakePing(10_000), launcher=make_launcher([]),
               interval=0.5, timeout=2.0,
               sleep=clock.sleep, monotonic=clock.monotonic)

    assert clock.t < 2.0 + 0.5 * 2, "should stop promptly once the deadline passes"


def test_a_failing_launcher_is_reported_not_raised():
    clock = FakeClock()

    result = start_anki(ping=FakePing(10_000),
                        launcher=make_launcher([], error=OSError("no such application")),
                        interval=0.5, timeout=60,
                        sleep=clock.sleep, monotonic=clock.monotonic)

    assert result.ok is False
    assert "no such application" in result.message
    assert clock.t == 0.0, "a failed launch must not then wait for the timeout"


def test_default_launcher_rejects_non_macos(monkeypatch):
    monkeypatch.setattr(settings, "PLATFORM", "linux")
    with pytest.raises(SettingsError, match="macOS"):
        settings.default_launcher()


def test_non_macos_fails_fast_instead_of_hanging(monkeypatch):
    monkeypatch.setattr(settings, "PLATFORM", "linux")
    clock = FakeClock()

    result = start_anki(ping=FakePing(10_000), interval=0.5, timeout=60,
                        sleep=clock.sleep, monotonic=clock.monotonic)

    assert result.ok is False
    assert "macOS" in result.message
    assert clock.t == 0.0


def test_result_message_is_never_empty():
    clock = FakeClock()
    result = start_anki(ping=FakePing(0), launcher=make_launcher([]),
                        sleep=clock.sleep, monotonic=clock.monotonic)
    assert result.message.strip(), "the UI shows this string verbatim"
