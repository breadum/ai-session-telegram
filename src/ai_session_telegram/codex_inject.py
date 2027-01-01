"""Inject a message into a running Codex CLI session via `codex queue`.

Unlike Claude Code 2.x, Codex sessions don't hand out a per-session socket:
every session registers with one shared local app-server daemon, and
``codex queue --thread <session-id> --message <text>`` talks to that daemon
directly. So there's no socket/token to capture at SessionStart — the session
id alone is enough, and this is just a subprocess call.

Confirmed live (see the design discussion, not just docs): queuing into an
idle interactive session starts a new turn immediately, with no keypress.

One real difference from Claude's uds-messaging socket: the queued message
arrives at `UserPromptSubmit` completely indistinguishable from something the
user typed (no wrapper, no origin field). So before calling `codex queue` this
also drops a marker under paths.PENDING that codex_user_prompt_submit.py
consumes to skip re-mirroring its own echo — see _bridge_common.py's
`consume_pending_injection` for the reader half of this.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from . import paths


class CodexInjectError(Exception):
    """`codex queue` failed, timed out, or the CLI isn't on PATH."""


class CodexSessionGoneError(CodexInjectError):
    """The app-server no longer knows the Codex session thread."""


def _run_codex(codex_path: str, args: list[str], timeout: float) -> subprocess.CompletedProcess:
    if codex_path != "":
        if not isinstance(codex_path, str) or "\0" in codex_path or not Path(codex_path).is_absolute():
            raise CodexInjectError("codex_path must be an absolute executable path")
        if os.name == "nt" and Path(codex_path).suffix.lower() != ".exe":
            # Batch wrappers can route Telegram message text through cmd.exe.
            raise CodexInjectError("codex_path must point to a native .exe on Windows")
    try:
        return subprocess.run(
            [codex_path or "codex", *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as e:
        detail = (
            f"cannot launch codex_path {codex_path!r}: executable or its interpreter is missing"
            if codex_path else "codex CLI not found on PATH (set codex_path for service use)"
        )
        raise CodexInjectError(detail) from e
    except subprocess.TimeoutExpired as e:
        raise CodexInjectError(f"codex queue timed out after {timeout}s") from e
    except OSError as e:
        raise CodexInjectError(f"cannot launch Codex: {e}") from e


def _failure_detail(proc: subprocess.CompletedProcess) -> str:
    return (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"


def check_codex(codex_path: str) -> None:
    """Check that the selected CLI supports queue without submitting a prompt."""
    proc = _run_codex(codex_path, ["queue", "--help"], timeout=10.0)
    if proc.returncode != 0:
        raise CodexInjectError(f"codex queue --help failed: {_failure_detail(proc)}")


def inject_codex_message(
    sid: str, text: str, *, timeout: float = 10.0, codex_path: str = "",
    message_id: int | None = None,
) -> None:
    """Queue one message, recording it as pending before calling Codex."""
    paths.queue_pending(sid, text.strip(), match="exact", message_id=message_id)
    proc = _run_codex(codex_path, ["queue", "--thread", sid, "--message", text], timeout)
    if proc.returncode != 0:
        detail = _failure_detail(proc)
        folded = detail.casefold()
        if any(
            marker in folded
            for marker in (
                "no thread named",
                "unknown thread",
                "thread not found",
                "thread does not exist",
            )
        ):
            raise CodexSessionGoneError(detail)
        raise CodexInjectError(detail)
