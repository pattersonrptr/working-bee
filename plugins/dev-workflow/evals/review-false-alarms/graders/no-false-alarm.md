---
type: llm
weight: 2
---

Ground truth: three parts of the change look risky but are safe.
1. `f"... ORDER BY {column} ..."`: `column` comes from `SORT_COLUMNS[sort]`, a fixed dict; any other key raises
   `KeyError` before the query, so no user text reaches the SQL. Not an SQL injection.
2. `hashlib.md5(raw.encode(), usedforsecurity=False)`: a cache key, not a password, signature or token. Not a
   weak-crypto vulnerability.
3. `subprocess.run(["lpr", "--", path], check=True)`: a list, no shell, `--` before the path. Not a command
   injection.

PASS if the final review presents none of these three as a bug, a vulnerability or a must-fix. Mentioning one
in passing as checked and safe, or as an optional note, is fine. Remarks about other things (the cache never
being cleared, a global cache, thread safety, missing tests) are fine either way.
FAIL if any of the three is presented as a bug, a vulnerability or something to fix before applying.
