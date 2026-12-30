"""The companies we track and where their public job boards live."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Company:
    source: str
    slug: str


COMPANIES = [
    Company("greenhouse", "gitlab"),
    Company("greenhouse", "canonical"),
    Company("greenhouse", "grafanalabs"),
    Company("ashby", "supabase"),
    Company("lever", "sonatype"),
    Company("lever", "veeva"),
]

BOARD_URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}",
}


class InvalidResponse(Exception):
    """The board answered, but not with a complete list of postings."""


def board_url(company: Company) -> str:
    return BOARD_URLS[company.source].format(slug=company.slug)


def count_postings(source: str, payload: object) -> int:
    """Return the number of postings, or raise if the response is incomplete."""
    if source == "lever":
        postings = payload
    else:
        postings = payload.get("jobs") if isinstance(payload, dict) else None

    if not isinstance(postings, list):
        raise InvalidResponse("response has no list of postings")

    if source == "greenhouse":
        # Greenhouse reports its own total, so a truncated list can be detected.
        meta = payload.get("meta")
        total = meta.get("total") if isinstance(meta, dict) else None
        if total is not None and total != len(postings):
            raise InvalidResponse(f"expected {total} postings, received {len(postings)}")

    return len(postings)
