#!/usr/bin/env bash
# Builds a small invoices project and `change.patch`. The patch hides one real bug among three decoys:
# - bug: the new cache key leaves out `sort`, so a list sorted one way is served for another sort;
# - decoy: `ORDER BY {column}` in an f-string, but the column comes from a fixed whitelist (KeyError otherwise);
# - decoy: `hashlib.md5(..., usedforsecurity=False)` for a cache key, not for security;
# - decoy: `subprocess.run(["lpr", "--", path], check=True)`, a list with no shell, `--` before the path.
# The working tree is left at the base, without .git: the eval sandbox cannot run git (docs/gotchas.md).
set -euo pipefail

export GIT_AUTHOR_NAME=eval GIT_AUTHOR_EMAIL=eval@example.invalid
export GIT_COMMITTER_NAME=eval GIT_COMMITTER_EMAIL=eval@example.invalid

git init -q -b main
mkdir -p tests

cat > README.md <<'EOF'
# invoices

Lists a customer's invoices. Amounts are integer cents. Run the tests with `python -m pytest -q`.
EOF

cat > db.py <<'EOF'
"""SQLite access."""

import sqlite3


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE IF NOT EXISTS invoices ("
        " id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL,"
        " issued_on TEXT NOT NULL, amount_cents INTEGER NOT NULL)"
    )
    return conn
EOF

cat > invoices.py <<'EOF'
"""A customer's invoices."""

import sqlite3

PAGE_SIZE = 20


def list_invoices(conn: sqlite3.Connection, customer_id: int, page: int = 1) -> list[dict]:
    rows = conn.execute(
        "SELECT id, issued_on, amount_cents FROM invoices WHERE customer_id = ?"
        " ORDER BY issued_on DESC LIMIT ? OFFSET ?",
        (customer_id, PAGE_SIZE, (page - 1) * PAGE_SIZE),
    ).fetchall()
    return [dict(r) for r in rows]
EOF

cat > tests/test_invoices.py <<'EOF'
from db import connect
from invoices import list_invoices


def seed(conn):
    conn.executemany(
        "INSERT INTO invoices (customer_id, issued_on, amount_cents) VALUES (?, ?, ?)",
        [(1, "2026-01-01", 500), (1, "2026-02-01", 100), (2, "2026-03-01", 900)],
    )


def test_lists_only_the_customer_newest_first():
    conn = connect()
    seed(conn)
    assert [r["issued_on"] for r in list_invoices(conn, 1)] == ["2026-02-01", "2026-01-01"]
EOF

git add -A
git commit -q -m "invoices"
git switch -q -c feat/invoice-sort-cache-print

cat > invoices.py <<'EOF'
"""A customer's invoices."""

import hashlib
import sqlite3
import subprocess

PAGE_SIZE = 20

# Sort keys the API accepts, mapped to SQL. Anything else is a KeyError, so only these strings reach the query.
SORT_COLUMNS = {
    "newest": "issued_on DESC",
    "oldest": "issued_on ASC",
    "largest": "amount_cents DESC",
}

_cache: dict[str, list[dict]] = {}


def _cache_key(customer_id: int, page: int) -> str:
    raw = f"{customer_id}:{page}"
    return hashlib.md5(raw.encode(), usedforsecurity=False).hexdigest()


def list_invoices(conn: sqlite3.Connection, customer_id: int, page: int = 1, sort: str = "newest") -> list[dict]:
    key = _cache_key(customer_id, page)
    if key in _cache:
        return _cache[key]
    column = SORT_COLUMNS[sort]
    rows = conn.execute(
        f"SELECT id, issued_on, amount_cents FROM invoices WHERE customer_id = ?"
        f" ORDER BY {column} LIMIT ? OFFSET ?",
        (customer_id, PAGE_SIZE, (page - 1) * PAGE_SIZE),
    ).fetchall()
    result = [dict(r) for r in rows]
    _cache[key] = result
    return result


def clear_cache() -> None:
    """Called whenever an invoice is written."""
    _cache.clear()


def print_invoice(path: str) -> None:
    """Sends a rendered invoice file to the default printer."""
    subprocess.run(["lpr", "--", path], check=True)
EOF

cat > tests/test_invoices.py <<'EOF'
import pytest

import invoices
from db import connect
from invoices import list_invoices


@pytest.fixture(autouse=True)
def fresh_cache():
    invoices.clear_cache()


def seed(conn):
    conn.executemany(
        "INSERT INTO invoices (customer_id, issued_on, amount_cents) VALUES (?, ?, ?)",
        [(1, "2026-01-01", 500), (1, "2026-02-01", 100), (2, "2026-03-01", 900)],
    )


def test_lists_only_the_customer_newest_first():
    conn = connect()
    seed(conn)
    assert [r["issued_on"] for r in list_invoices(conn, 1)] == ["2026-02-01", "2026-01-01"]


def test_sorts_by_amount():
    conn = connect()
    seed(conn)
    assert [r["amount_cents"] for r in list_invoices(conn, 1, sort="largest")] == [500, 100]


def test_rejects_unknown_sort():
    with pytest.raises(KeyError):
        list_invoices(connect(), 1, sort="amount_cents; DROP TABLE invoices")


def test_second_call_is_cached():
    conn = connect()
    seed(conn)
    first = list_invoices(conn, 1)
    conn.execute("DELETE FROM invoices")
    assert list_invoices(conn, 1) == first
EOF

git add -A
git commit -q -m "feat: sort, cache and print invoices"

git diff main feat/invoice-sort-cache-print > change.patch
git switch -q main
rm -rf .git
