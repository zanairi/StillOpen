"""Shared fixtures: a fake job board server and a throwaway test database."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import psycopg
import pytest
from psycopg import conninfo, sql

from stillopen import db
from stillopen.raw_store import RawStore

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://stillopen:stillopen@127.0.0.1:5432/stillopen_test"
)

DROP_CONNECTION = object()


class FakeBoard:
    """A local HTTP server that answers with whatever the test queued.

    The last queued answer is repeated for any further requests.
    """

    def __init__(self):
        self.requests = 0
        self._answers = []
        board = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                index = min(board.requests, len(board._answers) - 1)
                board.requests += 1
                status, body, delay = board._answers[index]
                time.sleep(delay)
                if body is DROP_CONNECTION:
                    return
                try:
                    self.send_response(status)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except ConnectionError:
                    pass  # The client gave up waiting, as a timeout test expects.

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}/jobs"
        threading.Thread(target=self._server.serve_forever, args=(0.02,), daemon=True).start()

    def answer(self, body, status=200, delay=0.0):
        if not isinstance(body, bytes) and body is not DROP_CONNECTION:
            body = json.dumps(body).encode()
        self._answers.append((status, body, delay))

    def close(self):
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def board():
    server = FakeBoard()
    yield server
    server.close()


@pytest.fixture
def client():
    with httpx.Client(timeout=0.3) as http_client:
        yield http_client


@pytest.fixture
def store(tmp_path):
    return RawStore(tmp_path / "raw")


@pytest.fixture(scope="session")
def test_database():
    name = conninfo.conninfo_to_dict(TEST_DATABASE_URL)["dbname"]
    # The conn fixture wipes this database, so never accept a real one.
    assert name.endswith("_test"), f"refusing to use {name} as a test database"

    admin_url = conninfo.make_conninfo(TEST_DATABASE_URL, dbname="postgres")
    with psycopg.connect(admin_url, autocommit=True, connect_timeout=5) as admin:
        exists = admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if not exists:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    return TEST_DATABASE_URL


@pytest.fixture
def conn(test_database):
    with db.connect(test_database) as connection:
        connection.execute("DROP SCHEMA public CASCADE")
        connection.execute("CREATE SCHEMA public")
        db.migrate(connection)
        yield connection
