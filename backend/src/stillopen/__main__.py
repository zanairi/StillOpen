"""Command line: python -m stillopen {scan,load,status}."""

import argparse
import sys
import time
from datetime import UTC, datetime

import httpx
import psycopg

from stillopen import config, db
from stillopen.boards import COMPANIES, Company, board_url
from stillopen.fetch import TIMEOUT, fetch_board
from stillopen.load import load_pending
from stillopen.raw_store import RawStore

PAUSE_BETWEEN_COMPANIES = 3.0


def main() -> int:
    parser = argparse.ArgumentParser(prog="stillopen")
    commands = parser.add_subparsers(dest="command", required=True)
    scan_parser = commands.add_parser("scan", help="read the job boards, then load the results")
    scan_parser.add_argument("--company", help="scan only the company with this board name")
    commands.add_parser("load", help="load saved scans into the database")
    commands.add_parser("status", help="show the latest scan of each company")
    args = parser.parse_args()

    store = RawStore(config.data_dir() / "raw")
    ok = True
    if args.command == "scan":
        companies = [c for c in COMPANIES if args.company in (None, c.slug)]
        if not companies:
            parser.error(f"unknown company: {args.company}")
        ok = scan(store, companies)

    try:
        with db.connect(config.database_url()) as conn:
            db.migrate(conn)
            if args.command == "status":
                return show_status(conn)
            return 0 if load(conn, store) and ok else 1
    except psycopg.OperationalError as exc:
        print(f"Database problem: {exc}".strip(), file=sys.stderr)
        print("Scans saved on disk will be loaded on the next run.", file=sys.stderr)
        return 1


def scan(store: RawStore, companies: list[Company]) -> bool:
    """Scan each company at most once per UTC day. Returns False if any scan failed."""
    ok = True
    contacted = False
    with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:
        for company in companies:
            name = f"{company.source}/{company.slug}"
            if store.succeeded_on(company, datetime.now(UTC).date()):
                print(f"{name}: already scanned today")
                continue
            if contacted:
                time.sleep(PAUSE_BETWEEN_COMPANIES)
            contacted = True

            started_at = datetime.now(UTC)
            result = fetch_board(client, board_url(company), company.source)
            store.save(company, started_at, result)
            if result.succeeded:
                print(f"{name}: {result.posting_count} postings")
            else:
                ok = False
                print(f"{name}: FAILED ({result.error})")
    return ok


def load(conn: psycopg.Connection, store: RawStore) -> bool:
    summary = load_pending(conn, store)
    print(f"Loaded {len(summary.loaded)} new scans into the database")
    for record, problem in summary.problems:
        print(f"Could not load {record.raw_path}: {problem}", file=sys.stderr)
    return not summary.problems


def show_status(conn: psycopg.Connection) -> int:
    """Print the latest scan of each company. Returns 1 if any of them failed."""
    rows = conn.execute(
        """
        SELECT DISTINCT ON (companies.id)
            companies.source, companies.slug, scans.started_at,
            scans.succeeded, scans.posting_count, scans.error
        FROM companies
        JOIN scans ON scans.company_id = companies.id
        ORDER BY companies.id, scans.started_at DESC
        """
    ).fetchall()
    for source, slug, started_at, succeeded, count, error in rows:
        outcome = f"{count} postings" if succeeded else f"FAILED ({error})"
        when = started_at.astimezone(UTC)
        print(f"{when:%Y-%m-%d %H:%M} UTC  {source}/{slug}: {outcome}")
    return 0 if rows and all(row[3] for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
