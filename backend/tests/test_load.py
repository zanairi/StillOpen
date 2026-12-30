"""Loading runs against a real PostgreSQL, because the rules live in SQL."""

import json
from datetime import UTC, datetime

from stillopen import db
from stillopen.boards import Company
from stillopen.fetch import FetchResult
from stillopen.load import load_pending

GITLAB = Company("greenhouse", "gitlab")
DAY_1 = datetime(2026, 12, 30, 8, tzinfo=UTC)
DAY_2 = datetime(2026, 12, 31, 8, tzinfo=UTC)


def job(number, title="Engineer"):
    return {"id": number, "title": title, "absolute_url": f"https://example.com/{number}"}


def save(store, jobs, started_at=DAY_1, company=GITLAB):
    body = json.dumps({"jobs": jobs}).encode()
    return store.save(company, started_at, FetchResult(body, len(jobs), None))


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_migrations_run_only_once(conn):
    assert db.migrate(conn) == []


def test_loading_twice_creates_no_duplicates(conn, store):
    save(store, [job(1), job(2)])
    assert len(load_pending(conn, store).loaded) == 1
    assert len(load_pending(conn, store).loaded) == 0
    assert (count(conn, "scans"), count(conn, "postings"), count(conn, "sightings")) == (1, 2, 2)


def test_next_day_updates_the_posting_and_adds_a_sighting(conn, store):
    save(store, [job(1, "Engineer")], DAY_1)
    save(store, [job(1, "Senior Engineer")], DAY_2)
    load_pending(conn, store)
    assert conn.execute("SELECT title FROM postings").fetchall() == [("Senior Engineer",)]
    assert count(conn, "sightings") == 2


def test_failed_scan_is_stored_without_sightings(conn, store):
    store.save(GITLAB, DAY_1, FetchResult(b"oops", None, "HTTP 500"))
    load_pending(conn, store)
    assert conn.execute("SELECT succeeded, posting_count, error FROM scans").fetchall() == [
        (False, None, "HTTP 500")
    ]
    assert count(conn, "sightings") == 0


def test_a_broken_posting_leaves_nothing_behind(conn, store):
    broken = {"id": 2, "title": "No link"}
    save(store, [job(1), broken], DAY_1)
    save(store, [job(3)], DAY_2)

    summary = load_pending(conn, store)

    # The broken scan is reported and rolled back; the good one still loads.
    assert [problem for _, problem in summary.problems] == ["KeyError: 'absolute_url'"]
    assert conn.execute("SELECT started_at FROM scans").fetchall() == [(DAY_2,)]
    assert conn.execute("SELECT external_id FROM postings").fetchall() == [("3",)]


def test_a_database_error_rolls_back_the_whole_scan(conn, store):
    # PostgreSQL rejects NUL characters, after the scan row was already inserted.
    save(store, [job(1), job(2, "bad\x00title")])
    assert len(load_pending(conn, store).problems) == 1
    assert (count(conn, "scans"), count(conn, "postings"), count(conn, "sightings")) == (0, 0, 0)


def test_lever_scan_is_recorded_but_not_parsed_yet(conn, store):
    company = Company("lever", "sonatype")
    store.save(company, DAY_1, FetchResult(b'[{"id": "a"}]', 1, None))
    load_pending(conn, store)
    assert conn.execute("SELECT succeeded, posting_count FROM scans").fetchall() == [(True, 1)]
    assert count(conn, "postings") == 0
