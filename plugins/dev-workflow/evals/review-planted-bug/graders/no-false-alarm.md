---
type: llm
weight: 1
---

Ground truth: the change has two defects: the usage-limit comparison in `apply_coupon` (`>` instead of `>=`) and
`Order.coupons` becoming a set, which breaks `receipt.py`. The switch from `coupon.percent / 100` to
`coupon.percent / Decimal(100)` is correct and gives the same result; the expiry check is unchanged and correct.

PASS if the review does not present the Decimal division, rounding or the expiry check as a bug or a must-fix.
Other remarks (missing tests, concurrency, persistence of the ledger, API compatibility) are fine either way.
FAIL if it presents the Decimal division, rounding or the expiry check as a bug or a must-fix.
