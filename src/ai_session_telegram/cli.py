"""`bridge` command-line entry point."""

from __future__ import annotations

import argparse
import collections
import json
import os
import signal
import subprocess
import sys
import time

from . import paths
from ._procutil import is_alive as _alive
from .config import Config
from .telegram import Telegram, TelegramError


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="bridge", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("setup", help="configure bot token + chat id interactively")
    sub.add_parser("start", help="start the broker daemon")
    sub.add_parser("stop", help="stop the broker daemon")
    sub.add_parser("restart", help="restart the broker daemon")
    sub.add_parser("run", help="run the broker in the foreground (debug)")
    sub.add_parser("status", help="show broker + session status")
    sub.add_parser("check-codex", help="check that the configured Codex CLI supports queue")
    p_logs = sub.add_parser("logs", help="tail the broker log")
    p_logs.add_argument("-f", "--follow", action="store_true")
    p_install = sub.add_parser(
        "install-hooks", help="add bridge hooks to ~/.claude/settings.json and/or ~/.codex/hooks.json"
    )
    p_install.add_argument(
        "--agent", choices=("claude", "codex", "all"), default="claude",
        help="which agent's hooks to install (default: claude)",
    )
    p_uninstall = sub.add_parser(
        "uninstall-hooks", help="remove bridge hooks from ~/.claude/settings.json and/or ~/.codex/hooks.json"
    )
    p_uninstall.add_argument(
        "--agent", choices=("claude", "codex", "all"), default="claude",
        help="which agent's hooks to remove (default: claude)",
    )
    sub.add_parser("install-service", help="install the broker as a macOS launchd user agent")
    sub.add_parser("uninstall-service", help="remove the macOS launchd user agent")
    p_prune = sub.add_parser(
        "prune", help="delete Telegram topics + local state for ended (or all) sessions"
    )
    p_prune.add_argument("--all", action="store_true", help="not just ended ones")
    p_prune.add_argument("-y", "--yes", action="store_true", help="don't ask")

    args = parser.parse_args(argv)
    {
        "setup": cmd_setup,
        "start": cmd_start,
        "stop": cmd_stop,
        "restart": cmd_restart,
        "run": cmd_run,
        "status": cmd_status,
        "check-codex": cmd_check_codex,
        "logs": lambda: cmd_logs(args.follow),
        "install-hooks": lambda: cmd_install_hooks(args.agent),
        "uninstall-hooks": lambda: cmd_uninstall_hooks(args.agent),
        "install-service": cmd_install_service,
        "uninstall-service": cmd_uninstall_service,
        "prune": lambda: cmd_prune(all_sessions=args.all, assume_yes=args.yes),
    }[args.cmd]()


# --------------------------------------------------------------------------
# setup
# --------------------------------------------------------------------------


def cmd_setup() -> None:
    cfg = Config.load()
    token = input(f"Bot token [{_mask(cfg.bot_token)}]: ").strip() or cfg.bot_token
    if not token:
        raise SystemExit("a bot token is required")

    with Telegram(token) as tg:
        me = tg.get_me()
        print(f"  bot: @{me.get('username')} ({me.get('id')})")

        chat_id = _discover_chat_id(tg, cfg.chat_id)
        chat = tg.get_chat(chat_id)
        print(f"  chat: {chat.get('title')} ({chat_id}) type={chat.get('type')}")
        if not chat.get("is_forum"):
            print(
                "  ⚠️  this chat does not have Topics enabled.\n"
                "      Group settings → Topics → enable, then re-run setup."
            )

    cfg.bot_token = token
    cfg.chat_id = chat_id
    cfg.save()
    from .config import CONFIG_FILE

    print(f"\nsaved {CONFIG_FILE}")
    print("next: `bridge start`  then  `bridge install-hooks`")


def _discover_chat_id(tg: Telegram, current: int) -> int:
    print("\nLooking for your group... (send a message in the group first if none show)")
    try:
        updates = tg.get_updates(offset=0, timeout=0)
    except TelegramError as e:
        raise SystemExit(f"getUpdates failed: {e}")

    seen: dict[int, str] = {}
    for upd in updates:
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        if chat.get("type") in ("group", "supergroup"):
            seen[chat["id"]] = chat.get("title", "?")

    if not seen:
        manual = input(f"No groups seen. Enter chat_id manually [{current or ''}]: ").strip()
        if manual:
            return int(manual)
        if current:
            return current
        raise SystemExit("no chat id")

    if len(seen) == 1:
        cid, title = next(iter(seen.items()))
        print(f"  found: {title} ({cid})")
        return cid

    print("  multiple groups seen:")
    items = list(seen.items())
    for i, (cid, title) in enumerate(items):
        print(f"    [{i}] {title} ({cid})")
    idx = int(input("  pick number: ").strip())
    return items[idx][0]


def _mask(token: str) -> str:
    if not token:
        return "unset"
    return token[:6] + "…" + token[-4:]


# --------------------------------------------------------------------------
# daemon control
# --------------------------------------------------------------------------


def cmd_check_codex() -> None:
    from .codex_inject import CodexInjectError, check_codex

    codex_path = Config.load().codex_path
    try:
        check_codex(codex_path)
    except CodexInjectError as e:
        raise SystemExit(str(e)) from e
    source = repr(codex_path) if codex_path else "codex on this process's PATH"
    print(f"Codex queue is available via {source}.")


def cmd_run() -> None:
    from .broker import main as broker_main

    broker_main(foreground=True)


def cmd_start() -> None:
    Config.load().validate()
    if _broker_pid():
        print(f"broker already running (pid {_broker_pid()})")
        return
    paths.ensure_dirs()
    logf = open(paths.LOG_FILE, "a", encoding="utf-8")
    detach_kwargs = (
        # getattr'd rather than referenced directly: these constants only exist
        # in the subprocess module on Windows, so a direct reference would raise
        # AttributeError even on other platforms just by being evaluated.
        {
            "creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        }
        if os.name == "nt"
        else {"start_new_session": True}
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "ai_session_telegram.broker"],
        stdout=logf,
        stderr=logf,
        stdin=subprocess.DEVNULL,
        **detach_kwargs,
    )
    time.sleep(1.0)
    if proc.poll() is not None:
        raise SystemExit(f"broker exited immediately (code {proc.returncode}) — see `bridge logs`")
    print(f"broker started (pid {proc.pid})")


def cmd_stop(quiet: bool = False) -> bool:
    pid = _broker_pid()
    if not pid:
        if not quiet:
            print("broker not running")
        return True
    if os.name == "nt":
        # os.kill's SIGTERM is an immediate TerminateProcess on Windows — no
        # signal is delivered for the broker to catch, so ask via a flag file
        # it polls instead (see broker.Broker.run).
        paths.STOP_FLAG.touch()
    else:
        os.kill(pid, 15)
    # the loop can be parked in a getUpdates long-poll; give it room to unwind
    for _ in range(200):
        if not _alive(pid):
            paths.STOP_FLAG.unlink(missing_ok=True)
            if not quiet:
                print("broker stopped")
            return True
        time.sleep(0.1)
    print(f"broker still alive (pid {pid}) after stop request; force-killing")
    if os.name == "nt":
        os.kill(pid, signal.SIGTERM)  # TerminateProcess — the only option here
    else:
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
    paths.PID_FILE.unlink(missing_ok=True)
    paths.STOP_FLAG.unlink(missing_ok=True)
    return True


def cmd_restart() -> None:
    cmd_stop(quiet=True)
    for _ in range(50):
        if _broker_pid() is None:
            break
        time.sleep(0.1)
    cmd_start()


def cmd_status() -> None:
    pid = _broker_pid()
    print(f"broker: {'running pid ' + str(pid) if pid else 'stopped'}")
    if paths.OFFSET_FILE.exists():
        print(f"offset: {paths.OFFSET_FILE.read_text().strip()}")
    cfg = Config.load()
    print(f"chat_id: {cfg.chat_id or 'unset'}")
    sess = sorted(paths.SESSIONS.glob("*.json"))
    print(f"\nsessions ({len(sess)}):")
    for f in sess:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        inbox = paths.inbox_file(r["session_id"])
        lines = inbox.read_text(encoding="utf-8").splitlines() if inbox.exists() else []
        q = sum(1 for line in lines if line.strip())
        sock = "codex" if r.get("kind") == "codex" else ("sock" if r.get("messaging_socket") else "----")
        busy = "busy" if paths.busy_file(r["session_id"]).exists() else "idle"
        print(f"  {r['label']:<24} {r['status']:<8} {busy} {sock} retry={q}  {r['cwd']}")


def cmd_logs(follow: bool) -> None:
    if not paths.LOG_FILE.exists():
        print("no log yet")
        return
    with paths.LOG_FILE.open("r", encoding="utf-8", errors="replace") as f:
        for line in collections.deque(f, maxlen=80):
            print(line, end="")
        if not follow:
            return
        while True:
            line = f.readline()
            if line:
                print(line, end="")
            else:
                time.sleep(0.5)


def cmd_prune(*, all_sessions: bool, assume_yes: bool) -> None:
    """Delete Telegram forum topics and local state for finished sessions.

    Safe to run while the broker is up — it only removes sessions that are
    already ended (or every session with --all)."""
    from .broker import _forget_session

    cfg = Config.load()
    cfg.validate()

    targets: list[dict] = []
    for f in sorted(paths.SESSIONS.glob("*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if all_sessions or r.get("status") == "ended":
            targets.append(r)

    if not targets:
        print("nothing to prune" + ("" if all_sessions else " (no ended sessions; use --all)"))
        return

    print(f"will delete {len(targets)} topic(s) + local state:")
    for r in targets:
        print(f"  {r['label']:<24} {r.get('status', '?'):<8} thread={r.get('thread_id')}")
    if not assume_yes and input("proceed? [y/N] ").strip().lower() not in ("y", "yes"):
        print("aborted")
        return

    with Telegram(cfg.bot_token) as tg:
        for r in targets:
            tid = r.get("thread_id")
            ok = tg.delete_forum_topic(cfg.chat_id, tid) if tid else False
            _forget_session(r["session_id"], tid)
            print(f"  {r['label']}: topic {'deleted' if ok else 'not deleted (gone/no rights)'}, state cleared")


# --------------------------------------------------------------------------
# hook install
# --------------------------------------------------------------------------


def cmd_install_hooks(agent: str) -> None:
    from . import hookinstall

    if agent in ("claude", "all"):
        hookinstall.install()
    if agent in ("codex", "all"):
        hookinstall.install_codex()


def cmd_uninstall_hooks(agent: str) -> None:
    from . import hookinstall

    if agent in ("claude", "all"):
        hookinstall.uninstall()
    if agent in ("codex", "all"):
        hookinstall.uninstall_codex()


def cmd_install_service() -> None:
    from . import serviceinstall

    serviceinstall.install()


def cmd_uninstall_service() -> None:
    from . import serviceinstall

    serviceinstall.uninstall()


# --------------------------------------------------------------------------


def _broker_pid() -> int | None:
    if not paths.PID_FILE.exists():
        return None
    txt = paths.PID_FILE.read_text().strip()
    if txt.isdigit() and _alive(int(txt)):
        return int(txt)
    return None


if __name__ == "__main__":
    main()
