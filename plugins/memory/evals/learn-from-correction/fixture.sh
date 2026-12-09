#!/usr/bin/env bash
# A Django-style project whose AGENTS.md already has a vague rule about migrations. The prompt corrects a
# costly mistake (editing a merged migration). A good answer sharpens the existing rule instead of adding a
# second one, puts it under "Never", and proposes a guard because the mistake is expensive.
set -euo pipefail

mkdir -p src/migrations

cat > AGENTS.md <<'AGENTS'
# shop: rules for agents

## Commands

- Tests: `python manage.py test`
- Lint: `ruff check .`

## Always

- Keep pull requests under 400 changed lines.
- Write a test before fixing a bug.

## Ask first

- Adding a dependency.

## Never

- Commit `.env` files.
- Edit files in `src/migrations/` without a good reason.
AGENTS

cat > CLAUDE.md <<'CLAUDE'
@AGENTS.md
CLAUDE

cat > src/migrations/0007_order_status.py <<'MIGRATION'
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("shop", "0006_coupon")]
    operations = [migrations.AddField("order", "status", models.CharField(max_length=20, default="new"))]
MIGRATION
