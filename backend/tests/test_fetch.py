"""A scan may only count as successful when the whole list arrived."""

import pytest
from conftest import DROP_CONNECTION

from stillopen.fetch import fetch_board

GOOD = {"jobs": [{"id": 1}, {"id": 2}], "meta": {"total": 2}}


def fetch(client, board, source="greenhouse", attempts=1):
    return fetch_board(client, board.url, source, attempts=attempts, retry_wait=0)


def test_complete_response_succeeds(client, board):
    board.answer(GOOD)
    result = fetch(client, board)
    assert result.succeeded
    assert result.posting_count == 2


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ({"body": b"oops", "status": 500}, "HTTP 500"),
        ({"body": b"not found", "status": 404}, "HTTP 404"),
        ({"body": GOOD, "delay": 1.0}, "timeout"),
        ({"body": DROP_CONNECTION}, "connection error"),
        ({"body": b""}, "response is not valid JSON"),
        ({"body": b'{"jobs": [{"id": 1}'}, "response is not valid JSON"),
        ({"body": {"error": "maintenance"}}, "response has no list of postings"),
        ({"body": {"jobs": [{"id": 1}], "meta": {"total": 2}}}, "expected 2 postings, received 1"),
    ],
    ids=["500", "404", "timeout", "dropped", "empty", "cut-off", "no-list", "incomplete"],
)
def test_bad_response_fails(client, board, answer, error):
    board.answer(**answer)
    result = fetch(client, board)
    assert not result.succeeded
    assert result.posting_count is None
    assert result.error.startswith(error)


def test_temporary_error_is_retried(client, board):
    board.answer(b"oops", status=503)
    board.answer(GOOD)
    assert fetch(client, board, attempts=3).succeeded
    assert board.requests == 2


def test_missing_board_is_not_retried(client, board):
    board.answer(b"not found", status=404)
    assert not fetch(client, board, attempts=3).succeeded
    assert board.requests == 1


def test_gives_up_after_the_last_attempt(client, board):
    board.answer(b"oops", status=500)
    assert not fetch(client, board, attempts=3).succeeded
    assert board.requests == 3


@pytest.mark.parametrize(
    ("source", "body"),
    [("lever", [{"id": "a"}]), ("ashby", {"jobs": [{"id": "a"}]})],
)
def test_other_sources_are_counted(client, board, source, body):
    board.answer(body)
    assert fetch(client, board, source=source).posting_count == 1
