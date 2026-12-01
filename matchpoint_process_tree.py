"""Bounded cleanup for subprocess trees owned by MATCHPOINT.

The caller creates the root process through :func:`spawn_owned_process` and
must call :func:`terminate_owned_process_tree` when the command completes or
is cancelled. POSIX uses a dedicated process group. Windows uses a Job Object
with kill-on-close when available and falls back to ``taskkill /T`` only while
the root process is still present.

This module never searches for or terminates processes outside the ownership
boundary created for the subprocess.
"""

from __future__ import annotations

import ctypes
import os
import signal
import subprocess
from pathlib import Path
from typing import Any


TERMINATION_TIMEOUT_SECONDS = 10.0


def owned_process_creation_kwargs() -> dict[str, Any]:
    if os.name == "nt":
        return {
            "creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        }
    return {"start_new_session": True}


def _windows_job_handle(process: Any) -> Any | None:
    if os.name != "nt":
        return None

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.CreateJobObjectW(None, None)
    if not handle:
        return None

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    limits = ExtendedLimitInformation()
    limits.BasicLimitInformation.LimitFlags = 0x2000  # KILL_ON_JOB_CLOSE
    if not kernel32.SetInformationJobObject(
        handle,
        9,  # JobObjectExtendedLimitInformation
        ctypes.byref(limits),
        ctypes.sizeof(limits),
    ):
        kernel32.CloseHandle(handle)
        return None

    process_handle = getattr(process, "_handle", None)
    if not process_handle or not kernel32.AssignProcessToJobObject(
        handle,
        process_handle,
    ):
        kernel32.CloseHandle(handle)
        return None
    return handle


def spawn_owned_process(command: list[str] | tuple[str, ...], **kwargs: Any) -> Any:
    """Start a process inside an ownership boundary and return its Popen object."""

    process = subprocess.Popen(
        list(command),
        **owned_process_creation_kwargs(),
        **kwargs,
    )
    job_handle = _windows_job_handle(process)
    if job_handle is not None:
        setattr(process, "_matchpoint_job_handle", job_handle)
    return process


def _close_windows_job(process: Any) -> bool:
    handle = getattr(process, "_matchpoint_job_handle", None)
    if handle is None or os.name != "nt":
        return False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    setattr(process, "_matchpoint_job_handle", None)
    kernel32.CloseHandle(handle)
    return True


def _linux_descendants(root_pid: int) -> list[int]:
    descendants: list[int] = []
    pending = [root_pid]
    while pending:
        parent_pid = pending.pop()
        children_file = Path(f"/proc/{parent_pid}/task/{parent_pid}/children")
        try:
            children = [int(value) for value in children_file.read_text().split()]
        except (FileNotFoundError, PermissionError, ValueError, OSError):
            children = []
        descendants.extend(children)
        pending.extend(children)
    return descendants


def _wait_after_termination(process: Any) -> None:
    try:
        process.wait(timeout=TERMINATION_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        pid = getattr(process, "pid", None)
        if isinstance(pid, int) and pid > 0 and os.name != "nt":
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        elif isinstance(pid, int) and pid > 0 and os.name == "nt":
            # A live Job Object is preferred. This is only the fallback path.
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=TERMINATION_TIMEOUT_SECONDS,
                check=False,
            )
        else:
            process.kill()
        process.wait(timeout=TERMINATION_TIMEOUT_SECONDS)


def terminate_owned_process_tree(process: Any) -> None:
    """Terminate only the process tree created by ``spawn_owned_process``.

    Cleanup is attempted even when the root process already exited. That is
    required for descendants that intentionally outlive their parent. On
    Windows the Job Object remains the ownership proof; on POSIX the original
    process-group id is used.
    """

    pid = getattr(process, "pid", None)
    if _close_windows_job(process):
        _wait_after_termination(process)
        return

    if not isinstance(pid, int) or pid <= 0:
        if process.poll() is None:
            process.terminate()
            _wait_after_termination(process)
        return

    if os.name == "nt":
        if process.poll() is None:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=TERMINATION_TIMEOUT_SECONDS,
                check=False,
            )
        _wait_after_termination(process)
        return

    # The root pid is also the process-group id because the process was
    # started with start_new_session=True. killpg remains effective after the
    # group leader exits while a descendant is still alive.
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    _wait_after_termination(process)
