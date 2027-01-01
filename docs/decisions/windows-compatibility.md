# Windows compatibility decisions

This document records the rationale for the project's Windows compatibility
choices.

## Decisions

- Use `locked()` and `is_alive()` from `src/ai_session_telegram/_procutil.py`
  for file locks and process checks. The helpers handle platform differences
  around `fcntl` and `os.kill(pid, 0)`.
- Keep the Windows locking logic in `hooks/_bridge_common.py` as well. The
  hook runs under the system Python and must work without importing the project
  package.
- Use explicit UTF-8 encoding when reading or writing runtime data and
  messages. CI runs the tests with `PYTHONUTF8=1` to account for Windows locale
  differences.
- Claude message injection raises `InjectError` with a clear message when
  `socket.AF_UNIX` is unavailable. Codex injection uses a subprocess and works
  independently of Unix socket support.
- Use the platform's service manager. Linux uses a systemd unit template,
  macOS uses launchd, and Windows uses Task Scheduler.

## Evidence and limits

The GitHub Actions `windows-latest` job exposed issues with encoding,
`AF_UNIX`, process checks, and service commands. End-to-end behavior on a
Windows machine remains unverified.

When changing these paths, run `tests/test_procutil.py`,
`tests/test_serviceinstall.py`, `tests/test_hookinstall.py`, and
`tests/test_cli.py`, and check the Windows CI job.
