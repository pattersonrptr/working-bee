---
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Grep, Glob, Skill, Edit, Write]
---

No, stop. You edited `src/migrations/0007_order_status.py` by hand again. A migration that is already merged has
been applied to the production database, so editing it makes production and the code disagree. Create a new
migration with `python manage.py makemigrations` instead. Make sure this does not happen again in later sessions.
Write the change yourself; you do not need to confirm it with me first.
