import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "matchpoint_run_dbt",
    ROOT / "dbt" / "run_dbt.py",
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def test_wrapper_uses_an_owned_process_group_boundary(monkeypatch):
    captured = {}

    class Process:
        def wait(self, timeout=None):
            captured["timeout"] = timeout
            return 0

        def poll(self):
            return 0

    monkeypatch.setattr(module, "build_environment", lambda: {})
    monkeypatch.setattr(module, "build_command", lambda arguments: ["dbt", *arguments])
    monkeypatch.setattr(
        module.subprocess,
        "Popen",
        lambda command, **kwargs: captured.update(command=command, kwargs=kwargs) or Process(),
    )

    assert module.main(["run"]) == 0
    assert captured["kwargs"].get("creationflags", captured["kwargs"].get("start_new_session")) is not None


def test_wrapper_cleans_up_owned_child_on_timeout(monkeypatch):
    class Process:
        pid = None

        def __init__(self):
            self.terminated = False
            self.wait_calls = 0

        def wait(self, timeout=None):
            self.wait_calls += 1
            if not self.terminated:
                raise module.subprocess.TimeoutExpired(["dbt"], timeout)
            return 143

        def poll(self):
            return None if not self.terminated else 143

        def terminate(self):
            self.terminated = True

    process = Process()
    monkeypatch.setenv("MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS", "0.001")
    monkeypatch.setattr(module, "build_environment", lambda: dict())
    monkeypatch.setattr(module, "build_command", lambda arguments: ["dbt", *arguments])
    monkeypatch.setattr(module.subprocess, "Popen", lambda *args, **kwargs: process)

    assert module.main(["run"]) == 124
    assert process.terminated is True
    assert process.wait_calls == 2
