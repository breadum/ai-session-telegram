"""Injecting into a Codex CLI session via `codex queue`."""

from __future__ import annotations

import json
import os
import subprocess

import pytest

from ai_session_telegram import paths
from ai_session_telegram.codex_inject import (
    CodexInjectError,
    CodexSessionGoneError,
    check_codex,
    inject_codex_message,
)


def _ok(cmd, **kwargs):
    return subprocess.CompletedProcess(cmd, 0, stdout="Queued message x for thread y.\n", stderr="")


def test_inject_calls_codex_queue_with_thread_and_message(monkeypatch):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return _ok(cmd, **kwargs)

    monkeypatch.setattr(subprocess, "run", fake_run)
    inject_codex_message("sid-1", "run the tests")

    assert calls == [["codex", "queue", "--thread", "sid-1", "--message", "run the tests"]]


def test_inject_records_pending_before_calling_codex(monkeypatch):
    monkeypatch.setattr(subprocess, "run", _ok)
    inject_codex_message("sid-2", "hello")

    items = json.loads(paths.pending_file("sid-2").read_text())
    assert items[0]["text"] == "hello"


def test_inject_records_pending_even_if_codex_call_then_fails(monkeypatch):
    def boom(cmd, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(CodexInjectError):
        inject_codex_message("sid-3", "hello")

    items = json.loads(paths.pending_file("sid-3").read_text())
    assert items[0]["text"] == "hello"


def test_inject_raises_on_nonzero_exit(monkeypatch):
    def fail(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="no thread named sid-4")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(CodexInjectError, match="no thread named sid-4"):
        inject_codex_message("sid-4", "hi")


def test_inject_distinguishes_gone_session(monkeypatch):
    def fail(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="no thread named sid-4")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(CodexSessionGoneError, match="no thread named sid-4"):
        inject_codex_message("sid-4", "hi")


def test_inject_raises_when_codex_missing(monkeypatch):
    def missing(cmd, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr(subprocess, "run", missing)
    with pytest.raises(CodexInjectError):
        inject_codex_message("sid-5", "hi")


def test_inject_raises_on_timeout(monkeypatch):
    def slow(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout", 10))

    monkeypatch.setattr(subprocess, "run", slow)
    with pytest.raises(CodexInjectError):
        inject_codex_message("sid-6", "hi")


def test_configured_codex_path_must_be_absolute():
    with pytest.raises(CodexInjectError, match="absolute executable path"):
        check_codex("bin/codex")


def test_missing_configured_codex_reports_path(tmp_path):
    executable = str(tmp_path / "Codex CLI" / "codex.exe")
    with pytest.raises(CodexInjectError, match="Codex CLI.*executable or its interpreter is missing"):
        check_codex(executable)


@pytest.mark.skipif(os.name == "nt", reason="uses a POSIX executable symlink")
def test_codex_recovers_when_stable_symlink_target_is_replaced(tmp_path, monkeypatch):
    launcher = tmp_path / "codex"
    marker = tmp_path / "version"
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("CODEX_TEST_MARKER", str(marker))
    for version in ("v1", "v2"):
        release = tmp_path / version
        release.write_text(
            f'#!/bin/sh\nprintf "%s" "{version}" > "$CODEX_TEST_MARKER"\n', encoding="utf-8",
        )
        release.chmod(0o700)
        launcher.unlink(missing_ok=True)
        launcher.symlink_to(release)
        inject_codex_message("sid-upgrade", "hello", codex_path=str(launcher))
        assert marker.read_text(encoding="utf-8") == version
        release.unlink()
        with pytest.raises(CodexInjectError, match="executable or its interpreter is missing"):
            check_codex(str(launcher))


@pytest.mark.skipif(os.name != "nt", reason="Windows-specific executable validation")
def test_check_codex_rejects_windows_batch_wrapper(tmp_path):
    with pytest.raises(CodexInjectError, match="native .exe on Windows"):
        check_codex(str(tmp_path / "codex.cmd"))
