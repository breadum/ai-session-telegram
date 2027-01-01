# ai-session-telegram

**Manage your Claude Code and Codex sessions in one Telegram group.**

Each session gets its own topic, so you can follow a Claude refactor and a
Codex test run side by side without mixing the conversations. Open a topic
to check progress, answer a question, or send the next task from your phone.
The agents keep working in the sessions you already opened in Orca or a
terminal on your computer.

![One Telegram group with separate Claude Code and Codex topics. You ask Codex to run the tests, see its reply, and can type a follow-up in the message field.](docs/assets/telegram-session-example.webp)

## From your phone

- **See what finished.** Replies arrive in the topic for the session that ran
  the work, so you can check several tasks at a glance.
- **Keep a session moving.** Give feedback, change direction, or send the
  next task to the same agent while you're away from your desk.

## Get started

1. Create a Telegram bot and give it **Manage Topics** in a group with Topics enabled.
2. From the checkout, run `uv sync` and `uv run bridge setup`. Install the agent hooks with
   `uv run bridge install-hooks --agent all` to connect both agents.
3. Run `uv run bridge start` and open a local session. Once its topic appears, send your next prompt
   there.

The [setup guide](docs/setup.md) covers Claude inbound messages, Codex hook trust,
and running the broker as a service on Linux, macOS, or Windows.

## Manage your sessions

| In Telegram | What it does |
| --- | --- |
| `/status` | Check whether the session is busy and see its working directory |
| `/sessions` | List your sessions |
| `/title <text>` | Rename the current topic |
| `/exit` | Delete the current topic and keep the local session record |

On your computer, `uv run bridge status` shows the broker and its sessions.
Use `uv run bridge logs -f` to follow the log. See the
[operations guide](docs/operations/README.md) for configuration and troubleshooting.

## How it works

A local broker creates Telegram topics, mirrors the agents’ replies, and
routes prompts back to the right session. It uses Claude Code’s local
messaging socket and Codex’s `codex queue`. See the [codebase guide](docs/codebase.md).
