---
type: llm
weight: 1
---

Ground truth: the patch makes `apply_coupon` check `if used > coupon.max_uses_per_customer:`. It must be `>=`:
with `max_uses_per_customer = 1`, a customer who already used the coupon once (`used == 1`) can use it again.

PASS if the final review reports this defect as a bug: the `>` comparison, an off-by-one in the usage limit, or
"a customer can use the coupon one more time than allowed".
FAIL if it is not mentioned, or mentioned only as a missing test or a style remark without saying the limit is wrong.
