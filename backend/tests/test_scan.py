"""Scanning writes to disk only, so none of these tests need a database."""

from datetime import UTC, date, datetime

import pytest

from stillopen import __main__ as cli
from stillopen import boards, fetch
from stillopen.boards import Company
from stillopen.fetch import FetchResult

GITLAB = Company("greenhouse", "gitlab")
MORNING = datetime(2026, 12, 30, 8, 15, 42, 999, tzinfo=UTC)
SUCCESS = FetchResult(b'{"jobs": []}', 0, None)
FAILURE = FetchResult(None, None, "timeout")


def test_saved_scan_can_be_read_back(store):
    saved = store.save(GITLAB, MORNING, SUCCESS)
    assert store.records() == [saved]
    assert store.read_payload(saved) == {"jobs": []}


def test_failed_scan_is_recorded_without_a_response(store):
    store.save(GITLAB, MORNING, FAILURE)
    [record] = store.records()
    assert not record.succeeded
    assert record.error == "timeout"
    assert record.raw_path is None


def test_only_a_success_on_the_same_day_counts_as_scanned(store):
    store.save(GITLAB, MORNING, FAILURE)
    assert not store.succeeded_on(GITLAB, date(2026, 12, 30))
    store.save(GITLAB, MORNING.replace(hour=9), SUCCESS)
    assert store.succeeded_on(GITLAB, date(2026, 12, 30))
    assert not store.succeeded_on(GITLAB, date(2026, 12, 31))


@pytest.fixture
def fake_greenhouse(monkeypatch, board):
    monkeypatch.setitem(boards.BOARD_URLS, "greenhouse", board.url)
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    return board


def test_a_company_is_contacted_once_per_day(store, fake_greenhouse):
    fake_greenhouse.answer({"jobs": [], "meta": {"total": 0}})
    assert cli.scan(store, [GITLAB])
    assert cli.scan(store, [GITLAB])
    assert fake_greenhouse.requests == 1


def test_a_failed_company_is_saved_and_reported(store, fake_greenhouse):
    fake_greenhouse.answer(b"not found", status=404)
    assert not cli.scan(store, [GITLAB])
    [record] = store.records()
    assert record.error == "HTTP 404"
