# StillOpen

StillOpen checks company job boards once a day and keeps the history, so you can
tell whether a job posting is really still open and for how long it has been up.

**Status:** early. The daily collector works. The open/closed rules, the API and
the web interface are not built yet.

## How it works

1. The collector reads each company's public job board (Greenhouse, Lever or Ashby).
2. The raw response is compressed and saved to disk first.
3. Saved scans are then loaded into PostgreSQL. If the database is down, they wait
   on disk and are loaded on the next run.

Only Greenhouse postings are parsed so far. Lever and Ashby responses are saved so
that their history is complete when their parsers are added.

Two rules shape the design:

- **A failed scan never means a posting was closed.** Failures are recorded, and an
  incomplete response counts as a failure.
- **A scan is stored completely or not at all.** Each one is loaded in a single
  transaction, because a half-stored scan would make open postings look closed.

## Run it

You need Docker and Python 3.12 or newer. On Windows, in PowerShell:

```powershell
docker compose up -d --wait
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m stillopen scan
```

| Command | What it does |
|---|---|
| `python -m stillopen scan` | Reads every board not yet scanned today (UTC), then loads the results |
| `python -m stillopen load` | Loads saved scans without contacting any board |
| `python -m stillopen status` | Shows the latest scan of each company |

`scripts/register-daily-scan.ps1` schedules a daily scan with Windows Task Scheduler.

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

The tests use a fake job board that returns errors, timeouts and broken responses,
and a separate `stillopen_test` database in the same PostgreSQL server.

## Check for leaks before committing

Turn on the pre-commit hook once per clone:

```powershell
git config core.hooksPath .githooks
```

It scans staged changes for secrets with [Gitleaks](https://github.com/gitleaks/gitleaks)
and for personal strings listed in `.git/info/personal-patterns`, a local file that is
never committed.

## AI assistance

The code so far was written by an AI coding agent (Claude Code). I set the goals and
product rules, made the design decisions, and review the results.
