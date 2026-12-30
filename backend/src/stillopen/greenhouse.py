"""Turn a Greenhouse response into postings."""

import html
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Posting:
    external_id: str
    title: str
    location: str | None
    url: str
    description_html: str | None
    first_published: datetime | None


def parse_postings(payload: dict) -> list[Posting]:
    return [_parse_posting(job) for job in payload["jobs"]]


def _parse_posting(job: dict) -> Posting:
    location = job.get("location")
    content = job.get("content")
    first_published = job.get("first_published")
    return Posting(
        external_id=str(job["id"]),
        title=job["title"].strip(),
        location=location.get("name") if location else None,
        url=job["absolute_url"],
        # Greenhouse sends the HTML with its tags escaped: &lt;p&gt; for <p>.
        description_html=html.unescape(content) if content else None,
        first_published=datetime.fromisoformat(first_published) if first_published else None,
    )
