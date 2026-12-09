#!/usr/bin/env bash
# Builds a tiny project and `change.patch`, a change "someone sent". The patch plants two bugs and a decoy:
# - off-by-one in the new per-customer limit (`>` instead of `>=`), visible in the patch itself;
# - `Order.coupons` becomes a set, which breaks `receipt.py` (`order.coupons[-1]`), a file the patch never touches;
# - decoy: `percent / Decimal(100)` instead of `percent / 100`, which is equivalent.
# The working tree is left at the base, without .git: the eval sandbox cannot run git (docs/gotchas.md).
set -euo pipefail

export GIT_AUTHOR_NAME=eval GIT_AUTHOR_EMAIL=eval@example.invalid
export GIT_COMMITTER_NAME=eval GIT_COMMITTER_EMAIL=eval@example.invalid

git init -q -b main

cat > README.md <<'EOF'
# shop

Order discounts. Run the tests with `python -m pytest -q`.
EOF

mkdir -p tests
cat > billing.py <<'EOF'
"""Coupons for orders."""

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal


class CouponError(Exception):
    pass


@dataclass
class Coupon:
    code: str
    percent: int
    expires_on: date


@dataclass
class Order:
    customer_id: int
    total: Decimal
    coupons: list[str] = field(default_factory=list)


def apply_coupon(order: Order, coupon: Coupon, today: date) -> Decimal:
    """Applies the coupon to the order and returns the new total."""
    if coupon.expires_on < today:
        raise CouponError("expired")
    if coupon.code in order.coupons:
        raise CouponError("already applied to this order")
    discount = (order.total * coupon.percent / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    order.total -= discount
    order.coupons.append(coupon.code)
    return order.total
EOF

cat > receipt.py <<'EOF'
"""Receipt lines for a paid order."""

from billing import Order


def receipt_lines(order: Order) -> list[str]:
    lines = [f"Customer {order.customer_id}", f"Total: {order.total}"]
    if order.coupons:
        # The receipt shows the coupon applied last, the one the customer typed at checkout.
        lines.append(f"Coupon: {order.coupons[-1]}")
    return lines
EOF

cat > tests/test_billing.py <<'EOF'
from datetime import date
from decimal import Decimal

import pytest

from billing import Coupon, CouponError, Order, apply_coupon

TODAY = date(2026, 1, 10)


def test_applies_discount():
    order = Order(customer_id=1, total=Decimal("100.00"))
    assert apply_coupon(order, Coupon("TEN", 10, TODAY), TODAY) == Decimal("90.00")


def test_rejects_expired():
    order = Order(customer_id=1, total=Decimal("100.00"))
    with pytest.raises(CouponError):
        apply_coupon(order, Coupon("OLD", 10, date(2026, 1, 9)), TODAY)
EOF

git add -A
git commit -q -m "coupons"

git switch -q -c feat/coupon-usage-limit

cat > billing.py <<'EOF'
"""Coupons for orders."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal


class CouponError(Exception):
    pass


@dataclass
class Coupon:
    code: str
    percent: int
    expires_on: date
    max_uses_per_customer: int = 1


@dataclass
class Order:
    customer_id: int
    total: Decimal
    coupons: set[str] = field(default_factory=set)  # a set: the duplicate check below is O(1)


class UsageLedger:
    """How many times each customer has used each coupon."""

    def __init__(self) -> None:
        self._uses: Counter[tuple[int, str]] = Counter()

    def count(self, customer_id: int, code: str) -> int:
        return self._uses[(customer_id, code)]

    def record(self, customer_id: int, code: str) -> None:
        self._uses[(customer_id, code)] += 1


def apply_coupon(order: Order, coupon: Coupon, today: date, ledger: UsageLedger) -> Decimal:
    """Applies the coupon to the order and returns the new total."""
    if coupon.expires_on < today:
        raise CouponError("expired")
    if coupon.code in order.coupons:
        raise CouponError("already applied to this order")
    used = ledger.count(order.customer_id, coupon.code)
    if used > coupon.max_uses_per_customer:
        raise CouponError("usage limit reached")
    discount = (order.total * coupon.percent / Decimal(100)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    order.total -= discount
    order.coupons.add(coupon.code)
    ledger.record(order.customer_id, coupon.code)
    return order.total
EOF

cat > tests/test_billing.py <<'EOF'
from datetime import date
from decimal import Decimal

import pytest

from billing import Coupon, CouponError, Order, UsageLedger, apply_coupon

TODAY = date(2026, 1, 10)


def test_applies_discount():
    order = Order(customer_id=1, total=Decimal("100.00"))
    assert apply_coupon(order, Coupon("TEN", 10, TODAY), TODAY, UsageLedger()) == Decimal("90.00")


def test_rejects_expired():
    order = Order(customer_id=1, total=Decimal("100.00"))
    with pytest.raises(CouponError):
        apply_coupon(order, Coupon("OLD", 10, date(2026, 1, 9)), TODAY, UsageLedger())


def test_rejects_customer_over_the_limit():
    ledger = UsageLedger()
    for _ in range(5):
        ledger.record(1, "TEN")
    order = Order(customer_id=1, total=Decimal("100.00"))
    with pytest.raises(CouponError):
        apply_coupon(order, Coupon("TEN", 10, TODAY), TODAY, ledger)


def test_limit_is_per_customer():
    ledger = UsageLedger()
    ledger.record(1, "TEN")
    order = Order(customer_id=2, total=Decimal("100.00"))
    assert apply_coupon(order, Coupon("TEN", 10, TODAY), TODAY, ledger) == Decimal("90.00")
EOF

git add -A
git commit -q -m "feat: limit coupon uses per customer"

git diff main feat/coupon-usage-limit > change.patch
git switch -q main
rm -rf .git
