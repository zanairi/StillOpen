from datetime import UTC, datetime

from stillopen.greenhouse import parse_postings

JOB = {
    "id": 101,
    "title": " Backend Engineer ",
    "location": {"name": "Remote, EMEA"},
    "absolute_url": "https://example.com/jobs/101",
    "content": "&lt;p&gt;Go &amp;amp; Python&lt;/p&gt;",
    "first_published": "2026-01-15T09:00:00-05:00",
}


def parse_one(**changes):
    [posting] = parse_postings({"jobs": [JOB | changes]})
    return posting


def test_reads_every_field():
    posting = parse_one()
    assert posting.external_id == "101"
    assert posting.title == "Backend Engineer"
    assert posting.location == "Remote, EMEA"
    assert posting.url == "https://example.com/jobs/101"
    assert posting.first_published == datetime(2026, 1, 15, 14, 0, tzinfo=UTC)


def test_description_html_is_unescaped_once():
    assert parse_one().description_html == "<p>Go &amp; Python</p>"


def test_optional_fields_may_be_missing():
    posting = parse_one(location=None, content=None, first_published=None)
    assert posting.location is None
    assert posting.description_html is None
    assert posting.first_published is None
