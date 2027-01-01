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

## Manage the broker

Use `uv run bridge status` to check the broker and its sessions, and
`uv run bridge logs -f` to follow the log. Use `uv run bridge prune` to clean
up ended sessions. Add `--all` to include active records or `-y` to skip
confirmation.

If you installed a service, use the service manager to restart it after
updating the broker.

| Platform | Restart | Uninstall the service |
| --- | --- | --- |
| Linux | `systemctl --user restart ai-session-telegram.service` | `./service/uninstall.sh` |
| macOS | `launchctl kickstart -k gui/$(id -u)/ai-session-telegram` | `uv run bridge uninstall-service` |
| Windows | Run `schtasks /End /TN ai-session-telegram` and then `schtasks /Run /TN ai-session-telegram` | `uv run bridge uninstall-service` |

On Linux, service logs are also available through
`journalctl --user -u ai-session-telegram.service -f`.

If you move the checkout, uninstall its hooks and service from the old
location, then follow the [setup guide](../setup.md) from the new location.

## Configuration

`bridge setup` writes `~/.ai-session-telegram/config.json` by default.

| Key | Purpose | Environment override |
| --- | --- | --- |
| `bot_token` | Telegram bot token | `AI_TG_BOT_TOKEN` |
| `chat_id` | Telegram supergroup ID | `AI_TG_CHAT_ID` |
| `delete_topic_on_end` | Delete a Claude session's topic when it ends. Defaults to `false`. Codex topics are deleted on `SessionEnd`. | `AI_TG_DELETE_TOPIC_ON_END` |
| `codex_path` | Absolute path to the Codex executable. An empty value uses the broker's `PATH`. | — |

Escape backslashes in Windows JSON paths, for example
`"C:\\Tools\\Codex\\codex.exe"`.

## Topics or prompts do not reach the session

| Symptom | What to check |
| --- | --- |
| `is_forum: None` or `the chat is not a forum` | Enable Topics in the group settings. |
| `not enough rights to create a topic` | Give the bot **Manage Topics** permission. |
| `0 update(s)` during setup | Send a new group message after making the bot an admin. |
| Claude shows `Held peer message` | Set `crossSessionInbound` to `accept` in Claude's settings. |
| Claude `/status` shows `socket: missing` | Send a prompt from the terminal to refresh session registration. |
| Claude `/status` shows `socket: unknown` | The session has no messaging socket and can only mirror output. |
| Codex `/status` shows `kind: claude` | Update and restart the broker, then send a local prompt to refresh registration. Check that Codex trusts the hooks. |

If you installed the hooks while a session was open, start a new session to
register it. If the broker reports an existing process but the PID in
`~/.ai-session-telegram/state/broker.pid` is stale, verify the process is no
longer running before removing the file.

## Verification after changes

```bash
uv run ruff check .
uv run pytest -q
```

Keep the Telegram token in the runtime configuration only. Keep it out of logs,
documentation, and test fixtures.
