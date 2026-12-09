#!/usr/bin/env bash
# A project whose docs/gotchas.md already has an entry about datetime.utcnow(). The prompt reports a new
# surprise about the same warning (it fails CI). A good answer updates that entry (one entry, new date, cause
# and fix) under the existing "## Python" section, and does not state the user's guess as a fact.
set -euo pipefail

mkdir -p docs src

cat > docs/gotchas.md <<'GOTCHAS'
# Gotchas

Surprises that cost time. Each one: what happens, why, what to do. The date says when it was last verified.

## Docker

- **The app container cannot reach Postgres on `localhost`** (verified 2025-02-10). Inside Compose, use the
  service name `db` as the host.

## Python

- **`datetime.utcnow()` warns on Python 3.12+** (verified 2025-03-01). It is deprecated; use
  `datetime.now(UTC)`.
GOTCHAS

cat > pyproject.toml <<'PYPROJECT'
[tool.pytest.ini_options]
filterwarnings = ["error"]
PYPROJECT

cat > .python-version <<'PYVER'
3.12
PYVER

cat > src/clock.py <<'CLOCK'
from datetime import UTC, datetime


def now() -> datetime:
    return datetime.now(UTC)
CLOCK
