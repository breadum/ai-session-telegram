#!/usr/bin/env python3
"""Have Claude ask in plain text during Telegram turns."""

import _bridge_common as bc


def main() -> None:
    ev = bc.read_event()
    sid = ev.get("session_id")
    if ev.get("tool_name") == "AskUserQuestion" and sid:
        try:
            telegram = (bc.BUSY / sid).read_text() == "telegram"
        except FileNotFoundError:
            telegram = False
        if telegram:
            bc.emit({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": "Ask in plain text and wait for a Telegram reply.",
                }
            })
    bc.emit()


if __name__ == "__main__":
    main()
