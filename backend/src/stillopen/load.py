"""Load scans from disk into the database."""

from dataclasses import dataclass, field

import psycopg

from stillopen.greenhouse import Posting, parse_postings
from stillopen.raw_store import RawStore, ScanRecord


@dataclass
class LoadSummary:
    loaded: list[ScanRecord] = field(default_factory=list)
    problems: list[tuple[ScanRecord, str]] = field(default_factory=list)


def load_pending(conn: psycopg.Connection, store: RawStore) -> LoadSummary:
    """Load every scan that is on disk but not in the database yet."""
    summary = LoadSummary()
    for record in store.records():
        try:
            if load_scan(conn, store, record):
                summary.loaded.append(record)
        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            OSError,
            psycopg.DataError,
            psycopg.IntegrityError,
        ) as exc:
            # We could not use a saved response. Nothing was stored for this
            # scan, so it is tried again on the next run.
            summary.problems.append((record, f"{type(exc).__name__}: {exc}"))
    return summary


def load_scan(conn: psycopg.Connection, store: RawStore, record: ScanRecord) -> bool:
    """Load one scan. Returns False if it was loaded before."""
    # One transaction: a scan is stored with all of its postings or not at all.
    # A half-stored scan would make the missing postings look closed.
    with conn.transaction():
        company_id = _company_id(conn, record)
        row = conn.execute(
            """
            INSERT INTO scans
                (company_id, started_at, succeeded, posting_count, error, raw_path)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (company_id, started_at) DO NOTHING
            RETURNING id
            """,
            (
                company_id,
                record.started_at,
                record.succeeded,
                record.posting_count,
                record.error,
                record.raw_path,
            ),
        ).fetchone()
        if row is None:
            return False

        # Lever and Ashby responses stay on disk until stage 4 can parse them.
        if record.succeeded and record.company.source == "greenhouse":
            postings = parse_postings(store.read_payload(record))
            _store_postings(conn, company_id, row[0], record.company.source, postings)
        return True


def _company_id(conn: psycopg.Connection, record: ScanRecord) -> int:
    company = (record.company.source, record.company.slug)
    conn.execute(
        "INSERT INTO companies (source, slug) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        company,
    )
    return conn.execute(
        "SELECT id FROM companies WHERE source = %s AND slug = %s", company
    ).fetchone()[0]


def _store_postings(
    conn: psycopg.Connection,
    company_id: int,
    scan_id: int,
    source: str,
    postings: list[Posting],
) -> None:
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO postings
                (company_id, source, external_id, title, location, url,
                 description_html, first_published)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (source, external_id) DO UPDATE SET
                title = EXCLUDED.title,
                location = EXCLUDED.location,
                url = EXCLUDED.url,
                description_html = EXCLUDED.description_html,
                first_published = EXCLUDED.first_published
            """,
            [
                (
                    company_id,
                    source,
                    posting.external_id,
                    posting.title,
                    posting.location,
                    posting.url,
                    posting.description_html,
                    posting.first_published,
                )
                for posting in postings
            ],
        )
    conn.execute(
        """
        INSERT INTO sightings (posting_id, scan_id)
        SELECT id, %s
        FROM postings
        WHERE source = %s AND external_id = ANY(%s)
        """,
        (scan_id, source, [posting.external_id for posting in postings]),
    )
