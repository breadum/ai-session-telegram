# Operations

## The broker appears to be running old code

By default, every checkout shares the runtime directory at
`~/.ai-session-telegram`. An existing broker prevents a second one from
starting, so the broker handling requests may still be running from an older
checkout.

Check the running process and broker logs.

```bash
ps aux | grep ai_session_telegram.broker
uv run bridge status
uv run bridge logs -f
```

Restart the broker using the instructions for your platform after changing
broker code. Changes to an existing hook script take effect on its next event
without a broker restart.

## The service cannot find the Codex executable

systemd, launchd, and Task Scheduler may use a different `PATH` from the
terminal. If the standalone launcher points to a missing executable, the
service may fail even when Codex works in the terminal.

1. Check the broker logs for `codex CLI not found on PATH` or
   `cannot launch codex_path`.
2. Install standalone Codex at a path that does not depend on the NVM version,
   or repair the existing launcher. Set `codex_path` in `config.json` to an
   absolute path that the installer preserves across updates. On Windows,
   point it to the native `codex.exe`.
3. Run `uv run bridge check-codex` to verify `queue` support. Restart the
   service if you changed the configuration. If you repaired the executable
   at the same path, the broker will use it on the next retry.
4. Check the broker log for `retry-injected`, which confirms that Codex
   accepted the message into its queue. Check the target session to confirm
   that it received the message.

## Stale Codex sessions

A Telegram topic may remain after Codex exits if the `SessionEnd` hook does
not record the exit. When a message arrives for that topic and `codex queue`
reports an unknown thread, such as `no thread named`, the broker treats the
session as stale. It removes the Telegram topic and its runtime routing state.

The broker keeps other queue failures in the inbox for retry, including
a missing executable or a timeout. Preserve this distinction when changing
error handling.

## Verification after changes

```bash
uv run ruff check .
uv run pytest -q
```

Keep the Telegram token in the runtime configuration only. Keep it out of logs,
documentation, and test fixtures.
