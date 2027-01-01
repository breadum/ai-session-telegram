# Set up ai-session-telegram

You'll need [uv](https://docs.astral.sh/uv/) and either Claude Code 2.x with
a session messaging socket or Codex with `codex queue`. Sessions started in
Orca use the same agent hooks as sessions started in a terminal.

## 1. Set up Telegram

Create a bot with `/newbot` in [@BotFather](https://t.me/BotFather). Add it to
your group, enable **Topics** in the group settings, and promote the bot to
admin with **Manage Topics** enabled. Send a new group message so setup can
discover the group.

## 2. Install the bridge

```bash
git clone https://github.com/breadum/ai-session-telegram
cd ai-session-telegram
uv sync
uv run bridge setup
```

Paste the bot token when prompted and select your group. Install hooks for
the agent you use.

| Agent | Command |
| --- | --- |
| Claude Code | `uv run bridge install-hooks --agent claude` |
| Codex | `uv run bridge install-hooks --agent codex` |
| Both | `uv run bridge install-hooks --agent all` |

## 3. Start a session

Start the broker with `uv run bridge start`.

- **Claude Code.** Add `"crossSessionInbound": "accept"` to the top level of
  `~/.claude/settings.json`, then open a new session. Claude Code creates its
  topic when the session starts.
- **Codex.** Open a new session and approve the installed hooks at the
  trust prompt. Send a first prompt in Codex to register its topic.

Open your session's topic and send a message. For unattended use, see [Agent permissions](#agent-permissions).

## Using Telegram

- Send a prompt in the session's topic. A 👀 reaction means Claude's socket
  accepted the message or Codex picked it up. If the session is busy, the
  prompt may wait for the current turn to finish.
- Follow replies in the topic. The bridge formats Markdown for Telegram and
  keeps columns aligned in tables.
- Answer Claude's plain-text questions in the same topic. The bridge blocks
  interactive questions on Telegram turns. Desktop turns use Claude's usual
  question behavior.

| Command | What it does |
| --- | --- |
| `/status` | Show session activity, delivery method, and working directory |
| `/title <text>` | Rename the topic. Claude can also title it from the conversation. |
| `/sessions` | List sessions |
| `/exit` | Delete the topic and keep the local session record |
| `/help` | List topic commands |

## Start the broker automatically

For automatic startup, stop the broker started in the quick start with
`uv run bridge stop`, then install the service for your platform.

| Platform | Command |
| --- | --- |
| Linux | `./service/install.sh` |
| macOS and Windows | `uv run bridge install-service` |

After updating an existing installation, rerun `uv run bridge install-hooks`
with the appropriate `--agent` option and open a new session if the update
changed hook registration.

Use `uv run bridge status` to check the broker and `uv run bridge logs -f`
to follow its logs. See the [operations guide](operations/README.md) for
service commands, configuration, and troubleshooting.

On Windows, Claude can mirror replies but needs a Python build with
`socket.AF_UNIX` to receive Telegram prompts. Codex uses a subprocess.
See the [Windows compatibility notes](decisions/windows-compatibility.md).

## Agent permissions

Messages from Telegram cannot approve an agent's local permission dialog.

- **Claude Code** treats Telegram input as a peer message and adds a heading
  and permission guidance. Use a trusted workspace and a suitable permission
  mode for tasks that need to run unattended. `acceptEdits` can cover edits
  in a trusted workspace. `--dangerously-skip-permissions` bypasses permission
  checks.
- **Codex** can run with `-a never` to skip interactive approval prompts
  while keeping the sandbox. Approve the installed hooks separately when
  Codex prompts you to trust them. `--dangerously-bypass-approvals-and-sandbox`
  disables both controls.
