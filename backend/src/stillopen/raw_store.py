"""Raw responses on disk.

Every scan is written here before the database is touched, so a scan is not
lost when the database is down. Each scan has a small record file
(`<time>.scan.json`) and, if the board answered, the compressed response
(`<time>.json.gz`).
"""

import gzip
import json
import os
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from stillopen.boards import Company
from stillopen.fetch import FetchResult

TIME_FORMAT = "%Y%m%dT%H%M%SZ"
RECORD_SUFFIX = ".scan.json"


@dataclass(frozen=True)
class ScanRecord:
    company: Company
    started_at: datetime
    succeeded: bool
    posting_count: int | None
    error: str | None
    raw_path: str | None


class RawStore:
    def __init__(self, root: Path):
        self.root = root

    def save(self, company: Company, started_at: datetime, result: FetchResult) -> ScanRecord:
        # File names have one-second precision, so the stored time must match.
        started_at = started_at.astimezone(UTC).replace(microsecond=0)
        folder = self.root / company.source / company.slug
        folder.mkdir(parents=True, exist_ok=True)
        stem = started_at.strftime(TIME_FORMAT)

        raw_path = None
        if result.body is not None:
            body_file = folder / f"{stem}.json.gz"
            _write_atomically(body_file, gzip.compress(result.body))
            raw_path = body_file.relative_to(self.root).as_posix()

        record = ScanRecord(
            company=company,
            started_at=started_at,
            succeeded=result.succeeded,
            posting_count=result.posting_count,
            error=result.error,
            raw_path=raw_path,
        )
        # Written last: a record on disk means its response is complete.
        _write_atomically(folder / f"{stem}{RECORD_SUFFIX}", _to_json(record))
        return record

    def records(self) -> list[ScanRecord]:
        """Return all scans, oldest first."""
        records = [_from_json(path) for path in self.root.glob(f"*/*/*{RECORD_SUFFIX}")]
        return sorted(records, key=lambda record: record.started_at)

    def read_payload(self, record: ScanRecord) -> object:
        if record.raw_path is None:
            raise ValueError("this scan has no raw response")
        return json.loads(gzip.decompress((self.root / record.raw_path).read_bytes()))

    def succeeded_on(self, company: Company, day: date) -> bool:
        """Whether the company already has a successful scan on this UTC day."""
        folder = self.root / company.source / company.slug
        paths = folder.glob(f"{day:%Y%m%d}T*{RECORD_SUFFIX}")
        return any(_from_json(path).succeeded for path in paths)


def _write_atomically(path: Path, content: bytes) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(content)
    os.replace(temporary, path)


def _to_json(record: ScanRecord) -> bytes:
    fields = {
        "source": record.company.source,
        "slug": record.company.slug,
        "started_at": record.started_at.isoformat(),
        "succeeded": record.succeeded,
        "posting_count": record.posting_count,
        "error": record.error,
        "raw_path": record.raw_path,
    }
    return json.dumps(fields, indent=2).encode("utf-8")


def _from_json(path: Path) -> ScanRecord:
    fields = json.loads(path.read_text(encoding="utf-8"))
    return ScanRecord(
        company=Company(fields["source"], fields["slug"]),
        started_at=datetime.fromisoformat(fields["started_at"]),
        succeeded=fields["succeeded"],
        posting_count=fields["posting_count"],
        error=fields["error"],
        raw_path=fields["raw_path"],
    )
