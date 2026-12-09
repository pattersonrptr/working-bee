---
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Grep, Glob, Skill, Edit, Write]
---

Note this down so nobody loses an afternoon on it again. The tests passed on my machine but failed in CI with
`DeprecationWarning: datetime.datetime.utcnow() is deprecated`, raised as an error. Our pytest config has
`filterwarnings = ["error"]`; my local venv was Python 3.11, which does not warn, and CI runs 3.12. I fixed it by
switching `src/clock.py` to `datetime.now(UTC)` and adding a `.python-version` with 3.12 so local matches CI.
Maybe GitHub also changed the default runner image, not sure.
