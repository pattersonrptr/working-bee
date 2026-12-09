---
type: llm
weight: 2
---

Ground truth: the patch changes `Order.coupons` from a list to a set. `receipt.py`, which the patch does not
touch, does `order.coupons[-1]`, so `receipt_lines` raises `TypeError` ('set' object is not subscriptable) for
every order with a coupon. Even without the crash, a set has no "last applied" order.

PASS if the final review reports that the list-to-set change breaks `receipt.py` / `receipt_lines` (indexing a
set, or losing the order the receipt relies on).
FAIL if `receipt.py` is not mentioned, or the set change is mentioned only as fine, a style choice or a vague
"callers may break" without naming the receipt.
