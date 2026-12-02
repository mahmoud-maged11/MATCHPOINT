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


def _start_real_dbt_chain(tmp_path):
    pid_file = tmp_path / "descendant.pid"
    stop_file = tmp_path / "stop.wrapper"
    cleanup_file = tmp_path / "cleanup.descendant"
    child_script = (
        "import os\n"
        "import signal\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "\n"
        "pid_file, stop_file, cleanup_file = sys.argv[1:4]\n"
        "stubborn = (\n"
        "    \"import signal, time; \"\n"
        "    \"signal.signal(signal.SIGTERM, signal.SIG_IGN); \"\n"
        "    \"time.sleep(60)\"\n"
        ")\n"
        "child = subprocess.Popen([sys.executable, '-c', stubborn])\n"
        "pid_file_tmp = pid_file + '.tmp'\n"
        "with open(pid_file_tmp, 'w', encoding='ascii') as handle:\n"
        "    handle.write(str(child.pid))\n"
        "    handle.flush()\n"
        "    os.fsync(handle.fileno())\n"
        "os.replace(pid_file_tmp, pid_file)\n"
        "while not os.path.exists(stop_file):\n"
        "    time.sleep(0.05)\n"
        "if os.path.exists(cleanup_file):\n"
        "    child.kill()\n"
        "    child.wait(timeout=5)\n"
        "os._exit(0)\n"
    )
    outer_script = (
        "import importlib.util, pathlib, sys; "
        f"root = pathlib.Path({str(ROOT)!r}); "
        "spec = importlib.util.spec_from_file_location('matchpoint_run_dbt', root / 'dbt' / 'run_dbt.py'); "
        "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); "
        f"module.build_command = lambda arguments: [sys.executable, '-c', {child_script!r}, {str(pid_file)!r}, {str(stop_file)!r}, {str(cleanup_file)!r}]; "
        "raise SystemExit(module.main(['run']))"
    )
    compile(child_script, "<generated-dbt-child>", "exec")
    compile(outer_script, "<generated-wrapper>", "exec")
    environment = {
        **os.environ,
        "PYTHONPATH": str(ROOT),
        "MATCHPOINT_PROCESS_TREE_ROOT": "1",
        "MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS": "10",
    }
    outer = spawn_owned_process(
        [sys.executable, "-c", outer_script],
        cwd=str(ROOT),
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    return outer, pid_file, stop_file, cleanup_file


def _wait_for_real_dbt_chain(outer, pid_file, tmp_path) -> int:
    descendant_pid = None
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not pid_file.exists():
        time.sleep(0.05)
    if not pid_file.exists():
        if outer.poll() is None:
            terminate_owned_process_tree(outer)
        _, stderr = outer.communicate(timeout=5)
        diagnostic = (stderr or b"").decode(errors="replace")
        diagnostic = diagnostic.replace(str(ROOT), "<repo>").replace(str(tmp_path), "<temp>")
        raise AssertionError(
            "run_dbt did not start its child chain; "
            f"wrapper_exit={outer.returncode}; stderr_tail={diagnostic[-1000:]}"
        )
    return int(pid_file.read_text(encoding="ascii"))


def test_downstream_wrapper_normal_completion_has_no_surviving_descendants(tmp_path):
    outer, pid_file, stop_file, cleanup_file = _start_real_dbt_chain(tmp_path)
    try:
        descendant_pid = _wait_for_real_dbt_chain(outer, pid_file, tmp_path)
        with _descendant_probe(descendant_pid) as probe:
            _assert_descendant_running(descendant_pid, probe)
            cleanup_file.write_text("cleanup", encoding="ascii")
            stop_file.write_text("stop", encoding="ascii")
            assert outer.wait(timeout=10) == 0
            _assert_descendant_stopped(descendant_pid, probe)
    finally:
        terminate_owned_process_tree(outer)


def test_forced_outer_wrapper_termination_cleans_running_dbt_chain(tmp_path):
    outer, pid_file, _, _ = _start_real_dbt_chain(tmp_path)
    try:
        descendant_pid = _wait_for_real_dbt_chain(outer, pid_file, tmp_path)
        with _descendant_probe(descendant_pid) as probe:
            _assert_descendant_running(descendant_pid, probe)
            terminate_owned_process_tree(outer)
            _assert_descendant_stopped(descendant_pid, probe)
    finally:
        terminate_owned_process_tree(outer)


def test_stubborn_dbt_descendant_is_cleaned_after_wrapper_parent_exit(tmp_path):
    outer, pid_file, stop_file, _ = _start_real_dbt_chain(tmp_path)
    try:
        descendant_pid = _wait_for_real_dbt_chain(outer, pid_file, tmp_path)
        with _descendant_probe(descendant_pid) as probe:
            _assert_descendant_running(descendant_pid, probe)
            stop_file.write_text("stop", encoding="ascii")
            assert outer.wait(timeout=10) == 0
            _assert_descendant_running(descendant_pid, probe)
            terminate_owned_process_tree(outer)
            _assert_descendant_stopped(descendant_pid, probe)
    finally:
        terminate_owned_process_tree(outer)
