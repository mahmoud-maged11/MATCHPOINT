"""Cross-platform behaviour of LocalSourceLock (Windows msvcrt / POSIX flock)."""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from scrapers.source_lock import LocalSourceLock, SourceAlreadyRunningError


def test_same_source_cannot_be_locked_twice(tmp_path):
    with LocalSourceLock(tmp_path).acquire("wuzzuf"):
        with pytest.raises(SourceAlreadyRunningError):
            with LocalSourceLock(tmp_path).acquire("wuzzuf"):
                pass


def test_different_sources_do_not_block_each_other(tmp_path):
    with LocalSourceLock(tmp_path).acquire("wuzzuf"):
        with LocalSourceLock(tmp_path).acquire("bayt"):
            pass


def test_lock_is_released_on_exit_and_after_errors(tmp_path):
    lock = LocalSourceLock(tmp_path)

    with lock.acquire("nti"):
        pass

    with lock.acquire("nti"):
        pass

    with pytest.raises(RuntimeError):
        with lock.acquire("nti"):
            raise RuntimeError("boom")

    with lock.acquire("nti"):
        pass


def test_egyincs_all_conflicts_with_each_endpoint(tmp_path):
    with LocalSourceLock(tmp_path).acquire("egyincs", "all"):
        for scope in ("jobs", "lp_course"):
            with pytest.raises(SourceAlreadyRunningError):
                with LocalSourceLock(tmp_path).acquire("egyincs", scope):
                    pass


def test_egyincs_endpoints_are_independent(tmp_path):
    with LocalSourceLock(tmp_path).acquire("egyincs", "jobs"):
        with LocalSourceLock(tmp_path).acquire("egyincs", "lp_course"):
            pass


def test_invalid_source_and_scope_are_rejected(tmp_path):
    lock = LocalSourceLock(tmp_path)

    with pytest.raises(ValueError):
        with lock.acquire("unknown"):
            pass

    with pytest.raises(ValueError):
        with lock.acquire("wuzzuf", "jobs"):
            pass


def test_default_directory_honours_environment_override(tmp_path, monkeypatch):
    target = tmp_path / "custom" / "locks"
    monkeypatch.setenv("MATCHPOINT_LOCK_DIR", str(target))

    lock = LocalSourceLock()

    assert lock.directory == target.resolve()
    assert target.is_dir()


def test_lock_is_exclusive_across_processes(tmp_path):
    child_code = (
        "import sys\n"
        "from scrapers.source_lock import LocalSourceLock\n"
        "with LocalSourceLock(sys.argv[1]).acquire('devpost'):\n"
        "    print('locked', flush=True)\n"
        "    sys.stdin.read()\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = os.getcwd()

    child = subprocess.Popen(
        [sys.executable, "-c", child_code, str(tmp_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    )

    try:
        assert child.stdout.readline().strip() == "locked"

        with pytest.raises(SourceAlreadyRunningError):
            with LocalSourceLock(tmp_path).acquire("devpost"):
                pass
    finally:
        child.stdin.close()
        child.wait(timeout=30)

    with LocalSourceLock(tmp_path).acquire("devpost"):
        pass