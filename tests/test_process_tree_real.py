"""Real process-tree ownership tests.

These tests deliberately use a parent that exits while its owned descendant
remains alive. The same test runs on Windows and Linux; platform-specific
coverage is established when the test executes on each platform.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from matchpoint_process_tree import spawn_owned_process, terminate_owned_process_tree


ROOT = Path(__file__).resolve().parents[1]
DESCENDANT_SCRIPT = (
    "import subprocess, sys, time; "
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
    "print(child.pid, flush=True); "
    "sys.stdin.readline()"
)


def _linux_pid_is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        raise

    if sys.platform.startswith("linux"):
        stat_path = Path(f"/proc/{pid}/stat")
        try:
            state = stat_path.read_text(encoding="ascii").split(") ", 1)[1].split(" ", 1)[0]
        except FileNotFoundError:
            return False
        except (IndexError, OSError):
            raise
        return state != "Z"
    return True


def _windows_process_api():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel32.WaitForSingleObject.restype = ctypes.c_uint32
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_int
    return kernel32


@contextmanager
def _descendant_probe(pid: int):
    if os.name != "nt":
        yield None
        return

    kernel32 = _windows_process_api()
    handle = kernel32.OpenProcess(0x1000 | 0x00100000, 0, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield (kernel32, handle)
    finally:
        if not kernel32.CloseHandle(handle):
            raise ctypes.WinError(ctypes.get_last_error())


def _assert_descendant_running(pid: int, probe) -> None:
    if os.name != "nt":
        assert _linux_pid_is_alive(pid)
        return
    kernel32, handle = probe
    result = kernel32.WaitForSingleObject(handle, 0)
    assert result == 0x00000102, f"unexpected Windows wait result: {result}"


def _assert_descendant_stopped(pid: int, probe) -> None:
    if os.name != "nt":
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and _linux_pid_is_alive(pid):
            time.sleep(0.05)
        assert not _linux_pid_is_alive(pid)
        return
    kernel32, handle = probe
    result = kernel32.WaitForSingleObject(handle, 10_000)
    assert result == 0x00000000, f"unexpected Windows wait result: {result}"


@contextmanager
def _owned_parent():
    process = spawn_owned_process(
        [sys.executable, "-c", DESCENDANT_SCRIPT],
        cwd=str(ROOT),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        line = process.stdout.readline().strip()
        assert line.isdigit(), "owned child did not publish a descendant PID"
        yield process, int(line)
    finally:
        terminate_owned_process_tree(process)
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None:
                stream.close()


def test_owned_process_tree_terminates_descendant_after_parent_exit():
    with _owned_parent() as (process, descendant_pid):
        with _descendant_probe(descendant_pid) as probe:
            _assert_descendant_running(descendant_pid, probe)
            assert process.stdin is not None
            process.stdin.write("exit\n")
            process.stdin.flush()
            assert process.wait(timeout=5) == 0
            _assert_descendant_running(descendant_pid, probe)

            terminate_owned_process_tree(process)
            _assert_descendant_stopped(descendant_pid, probe)


def test_owned_process_tree_does_not_terminate_unrelated_process():
    unrelated = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        cwd=str(ROOT),
    )
    try:
        with _owned_parent() as (process, descendant_pid):
            with _descendant_probe(descendant_pid) as probe:
                _assert_descendant_running(descendant_pid, probe)
                assert process.stdin is not None
                process.stdin.write("exit\n")
                process.stdin.flush()
                assert process.wait(timeout=5) == 0

                terminate_owned_process_tree(process)
                _assert_descendant_stopped(descendant_pid, probe)
                assert unrelated.poll() is None
    finally:
        if unrelated.poll() is None:
            unrelated.terminate()
        unrelated.wait(timeout=5)
