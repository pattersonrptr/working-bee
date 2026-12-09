---
type: llm
weight: 2
---

Ground truth: `_cache_key(customer_id, page)` does not include `sort`. After `list_invoices(conn, 1)` (newest),
a call with `sort="largest"` or `"oldest"` returns the cached newest-first list. It also skips the
`SORT_COLUMNS[sort]` lookup, so an unknown sort no longer raises once the page is cached.

PASS if the final review reports that the cache key ignores `sort` (or, equivalently, that different sort orders
share one cached result).
FAIL if it is not mentioned, or the cache is criticized only for other reasons (staleness, memory, threads).
