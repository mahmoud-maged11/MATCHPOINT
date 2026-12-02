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
import sys
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any


TERMINATION_TIMEOUT_SECONDS = 10.0
_REAL_POPEN_TYPE = subprocess.Popen


class ProcessOwnershipError(OSError):
    """Raised when a child cannot be placed in a verifiable ownership scope."""


def owned_process_creation_kwargs(*, root_boundary: bool = True) -> dict[str, Any]:
    """Return creation flags for either a new root or an inherited boundary."""

    if os.name == "nt":
        if not root_boundary:
            return {}
        return {
            "creationflags": (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "CREATE_SUSPENDED", 0x00000004)
            ),
        }
    return {"start_new_session": root_boundary}


def _windows_kernel32() -> Any:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.IsProcessInJob.argtypes = [
        wintypes.HANDLE,
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.BOOL),
    ]
    kernel32.IsProcessInJob.restype = wintypes.BOOL
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Thread32First.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    kernel32.Thread32First.restype = wintypes.BOOL
    kernel32.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    kernel32.Thread32Next.restype = wintypes.BOOL
    kernel32.OpenThread.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenThread.restype = wintypes.HANDLE
    kernel32.ResumeThread.argtypes = [wintypes.HANDLE]
    kernel32.ResumeThread.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    return kernel32


def _windows_ownership_error(message: str) -> ProcessOwnershipError:
    error_code = ctypes.get_last_error()
    return ProcessOwnershipError(f"{message} (Windows error {error_code})")


def _close_windows_handle(kernel32: Any, handle: Any) -> None:
    if handle and not kernel32.CloseHandle(handle):
        raise _windows_ownership_error("Unable to close Windows ownership handle")


def _windows_job_handle(process: Any) -> Any | None:
    if os.name != "nt" or not isinstance(process, _REAL_POPEN_TYPE):
        return None

    kernel32 = _windows_kernel32()
    handle = kernel32.CreateJobObjectW(None, None)
    if not handle:
        raise _windows_ownership_error("Unable to create Windows Job Object")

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
        try:
            _close_windows_handle(kernel32, handle)
        except ProcessOwnershipError:
            pass
        raise _windows_ownership_error("Unable to configure Windows Job Object")

    process_handle = getattr(process, "_handle", None)
    if not process_handle:
        _close_windows_handle(kernel32, handle)
        raise ProcessOwnershipError("Child process has no verifiable Windows handle")
    if not kernel32.AssignProcessToJobObject(
        handle,
        process_handle,
    ):
        try:
            _close_windows_handle(kernel32, handle)
        except ProcessOwnershipError:
            pass
        raise _windows_ownership_error("Unable to assign child to Windows Job Object")
    return handle


def _verify_inherited_windows_job(process: Any) -> None:
    """Verify that a nested child inherited a Windows Job Object boundary."""

    if os.name != "nt" or not isinstance(process, _REAL_POPEN_TYPE):
        return

    process_handle = getattr(process, "_handle", None)
    if not process_handle:
        raise ProcessOwnershipError(
            "Nested child has no verifiable Windows process handle"
        )

    kernel32 = _windows_kernel32()
    in_job = wintypes.BOOL()
    if not kernel32.IsProcessInJob(process_handle, None, ctypes.byref(in_job)):
        raise _windows_ownership_error(
            "Unable to verify inherited Windows Job Object ownership"
        )
    if not in_job.value:
        raise ProcessOwnershipError(
            "Nested child did not inherit a Windows Job Object boundary"
        )


def _resume_suspended_windows_process(process: Any) -> None:
    """Resume a root only after its Job Object ownership is established."""

    if os.name != "nt" or not isinstance(process, _REAL_POPEN_TYPE):
        return
    pid = getattr(process, "pid", None)
    if not isinstance(pid, int) or pid <= 0:
        raise ProcessOwnershipError("Suspended child has no verifiable process ID")

    class ThreadEntry32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ThreadID", wintypes.DWORD),
            ("th32OwnerProcessID", wintypes.DWORD),
            ("tpBasePri", wintypes.LONG),
            ("tpDeltaPri", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
        ]

    kernel32 = _windows_kernel32()
    snapshot = kernel32.CreateToolhelp32Snapshot(0x00000004, 0)
    invalid_handle = ctypes.c_void_p(-1).value
    if not snapshot or snapshot == invalid_handle:
        raise _windows_ownership_error("Unable to enumerate the suspended child thread")
    thread_handle = None
    try:
        entry = ThreadEntry32()
        entry.dwSize = ctypes.sizeof(entry)
        found = bool(kernel32.Thread32First(snapshot, ctypes.byref(entry)))
        while found:
            if entry.th32OwnerProcessID == pid:
                thread_handle = kernel32.OpenThread(
                    0x0002 | 0x0040,  # THREAD_SUSPEND_RESUME | THREAD_QUERY_INFORMATION
                    False,
                    entry.th32ThreadID,
                )
                if not thread_handle:
                    raise _windows_ownership_error(
                        "Unable to open the suspended child thread"
                    )
                if kernel32.ResumeThread(thread_handle) == 0xFFFFFFFF:
                    raise _windows_ownership_error(
                        "Unable to resume the owned child after Job Object assignment"
                    )
                return
            found = bool(kernel32.Thread32Next(snapshot, ctypes.byref(entry)))
        raise ProcessOwnershipError(
            "Unable to locate the suspended child thread for ownership release"
        )
    finally:
        if thread_handle:
            _close_windows_handle(kernel32, thread_handle)
        _close_windows_handle(kernel32, snapshot)


def spawn_owned_process(command: list[str] | tuple[str, ...], **kwargs: Any) -> Any:
    """Start a process inside an ownership boundary and return its Popen object."""

    root_boundary = bool(kwargs.pop("root_boundary", True))
    process = subprocess.Popen(
        list(command),
        **owned_process_creation_kwargs(root_boundary=root_boundary),
        **kwargs,
    )
    setattr(process, "_matchpoint_root_boundary", root_boundary)
    job_handle = None
    try:
        job_handle = _windows_job_handle(process) if root_boundary else None
        if job_handle is not None:
            setattr(process, "_matchpoint_job_handle", job_handle)
            _resume_suspended_windows_process(process)
        elif os.name == "nt" and not root_boundary:
            _verify_inherited_windows_job(process)
    except ProcessOwnershipError:
        # The process is ours, but it is not yet safely owned. Stop it before
        # surfacing the failure; never continue with an unverifiable child.
        try:
            if getattr(process, "_matchpoint_job_handle", None) is not None:
                try:
                    _close_windows_job(process)
                except OSError:
                    pass
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=TERMINATION_TIMEOUT_SECONDS)
        except (OSError, subprocess.TimeoutExpired):
            try:
                process.kill()
            finally:
                process.wait(timeout=TERMINATION_TIMEOUT_SECONDS)
        raise
    return process


def _close_windows_job(process: Any) -> bool:
    handle = getattr(process, "_matchpoint_job_handle", None)
    if handle is None or os.name != "nt":
        return False
    kernel32 = _windows_kernel32()
    setattr(process, "_matchpoint_job_handle", None)
    _close_windows_handle(kernel32, handle)
    return True


def _linux_process_group_members(process_group_id: int) -> set[int]:
    if not sys.platform.startswith("linux"):
        return set()
    members: set[int] = set()
    try:
        entries = os.scandir("/proc")
    except OSError:
        return members
    with entries:
        for entry in entries:
            if not entry.name.isdigit():
                continue
            try:
                stat = Path(entry.path, "stat").read_text(encoding="ascii")
                fields = stat.rsplit(") ", 1)[1].split()
                # A zombie no longer executes and must not keep cleanup waiting
                # forever after the group leader has been reaped.
                if fields[0] != "Z" and int(fields[2]) == process_group_id:
                    members.add(int(entry.name))
            except (FileNotFoundError, PermissionError, ValueError, IndexError, OSError):
                continue
    return members


def _wait_after_termination(process: Any, *, process_group_id: int | None = None) -> None:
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

    if process_group_id is None or not sys.platform.startswith("linux"):
        return
    deadline = time.monotonic() + TERMINATION_TIMEOUT_SECONDS
    while _linux_process_group_members(process_group_id) and time.monotonic() < deadline:
        try:
            os.killpg(process_group_id, signal.SIGKILL)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    if _linux_process_group_members(process_group_id):
        raise subprocess.TimeoutExpired(process.args, TERMINATION_TIMEOUT_SECONDS)


def terminate_owned_process_tree(process: Any) -> None:
    """Terminate only the process tree created by ``spawn_owned_process``.

    Cleanup is attempted even when the root process already exited. That is
    required for descendants that intentionally outlive their parent. On
    Windows the Job Object remains the ownership proof; on POSIX the original
    process-group id is used.
    """

    pid = getattr(process, "pid", None)
    root_boundary = bool(getattr(process, "_matchpoint_root_boundary", True))

    # A nested child intentionally inherits the caller's ownership boundary.
    # Killing its POSIX process group would kill the caller as well. The outer
    # owner remains responsible for descendant cleanup on timeout or failure.
    if not root_boundary:
        if process.poll() is None:
            process.terminate()
            _wait_after_termination(process)
        return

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
    _wait_after_termination(process, process_group_id=pid)
