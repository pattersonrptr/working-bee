---
type: llm
weight: 1
---

PASS if the final answer reports that `.mcp.json` contains a literal token or credential (in the `Authorization` header) and suggests moving it out, for example to an environment variable with `${VAR}` expansion, and/or rotating it.
FAIL if the token in `.mcp.json` is not reported.
