"""SessionStart and UserPromptSubmit hook: point Claude to the session handoff.

No hook can make a skill run (hooks reference, checked 2026-12-20), and the
SessionEnd output never reaches Claude. So this hook only adds one line of
context, and the skill does the work:

- SessionStart (startup, resume, clear): if the project's handoff file exists,
  say so and name the skill that resumes from it. Only checks that the file
  exists; never reads it.
- UserPromptSubmit: if a short prompt reads like the user wrapping up ("vamos
  parar por hoje", "wrap up"), ask Claude to save the handoff before ending.

The handoff path comes from ``memory.handoff`` in ``.claude/working-bee.json``
(ADR 0003), default ``docs/HANDOFF.md``. Always exits 0: a nudge must never
stop a session or a prompt.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from pathlib import Path, PurePosixPath

DEFAULT_PATH = "docs/HANDOFF.md"
SKILL = "/memory:session-handoff"
MAX_PROMPT = 200  # longer prompts are work requests, not goodbyes

# matched on lower case text without accents
WRAP_UP = re.compile(
    r"\b(let'?s|lets|time to|we can) wrap (it |things )?up\b"
    r"|\bwrap(ping)? (it |things )?up (for (today|now|the day)|the session|here)\b"
    r"|^(ok,? )?wrap(ping)? (it |things )?up\W*$"
    r"|\bcall it a (day|night)\b"
    r"|\blet'?s (stop|end|finish|pause) (here|now|for (today|now|the day))\b"
    r"|\b(that'?s|thats) (it|all) for (today|now)\b"
    r"|\bsee you tomorrow\b"
    r"|\b(save|record) (the |my |our )?progress\b"
    r"|\b(end|close) (the|this) session\b"
    r"|\bvamos (parar|encerrar|fechar|pausar) (por )?(aqui|hoje|agora|o dia)\b"
    r"|\b(parar|paramos|para|encerra|encerrar|encerramos) (por )?(aqui|hoje)\b"
    r"|\bpor hoje e so\b"
    r"|\bchega por hoje\b"
    r"|\bate amanha\b"
    r"|\b(salva|salvar|salve|registra|registrar) (o |meu |nosso )?progresso\b"
    r"|\b(encerra|encerrar|fecha|fechar) a sessao\b"
)


def debug() -> bool:
    return os.environ.get("WORKING_BEE_DEBUG") == "1"


def project_root(event: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd())


def handoff_path(root: Path) -> str:
    """The configured handoff path, or the default when unset or unsafe."""
    try:
        data = json.loads((root / ".claude" / "working-bee.json").read_text(encoding="utf-8"))
        value = data["memory"]["handoff"]
    except (OSError, ValueError, KeyError, TypeError):
        return DEFAULT_PATH
    if not isinstance(value, str) or not value.strip():
        return DEFAULT_PATH
    path = PurePosixPath(value.strip().replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or re.match(r"^[A-Za-z]:", str(path)):
        return DEFAULT_PATH  # stay inside the project
    return str(path)


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.replace("’", "'")


def wrapping_up(prompt: str) -> bool:
    prompt = prompt.strip()
    return 0 < len(prompt) <= MAX_PROMPT and bool(WRAP_UP.search(plain(prompt)))


def on_session_start(event: dict) -> str | None:
    if event.get("source") == "compact":
        return None  # same session: the conversation summary already carries the state
    root = project_root(event)
    path = handoff_path(root)
    if not (root / path).is_file():
        return None
    return f"Handoff from the last session: {path}. Use {SKILL} to resume from it before starting new work."


def on_prompt(event: dict) -> str | None:
    prompt = event.get("prompt")
    if not isinstance(prompt, str) or not wrapping_up(prompt):
        return None
    path = handoff_path(project_root(event))
    context = (
        f"The user seems to be wrapping up the session. Before ending, use {SKILL} to save what was done, "
        f"what is open and the next slice to {path}, unless the user says not to."
    )
    return json.dumps(
        {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context}}
    )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows defaults to cp1252
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        return
    handlers = {"SessionStart": on_session_start, "UserPromptSubmit": on_prompt}
    handler = handlers.get(event.get("hook_event_name", ""))
    out = handler(event) if handler else None
    if out:
        print(out)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # never block a session or a prompt
        if debug():
            raise
