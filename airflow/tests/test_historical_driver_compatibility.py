import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import Mock

import pytest


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "dags"
    / "historical_recovery.py"
)


@pytest.fixture
def recovery_module():
    name = "_historical_driver_compatibility_test"
    spec = importlib.util.spec_from_file_location(
        name, MODULE_PATH
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module

    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(name, None)


@pytest.mark.parametrize(
    "driver_module, expected_calls",
    [
        ("psycopg2.extensions", 1),
        ("psycopg", 0),
        ("synthetic_driver", 0),
    ],
)
def test_uuid_adapter_driver_selection(
    monkeypatch,
    recovery_module,
    driver_module,
    expected_calls,
):
    register = Mock()

    package = types.ModuleType("psycopg2")
    extras = types.ModuleType("psycopg2.extras")
    extras.register_uuid = register
    package.extras = extras

    monkeypatch.setitem(sys.modules, "psycopg2", package)
    monkeypatch.setitem(sys.modules, "psycopg2.extras", extras)

    connection_type = type(
        "Connection",
        (),
        {"__module__": driver_module},
    )

    connection = connection_type()

    recovery_module._configure_historical_uuid_adapter(
        connection
    )

    assert register.call_count == expected_calls

    if expected_calls:
        register.assert_called_once_with(
            conn_or_curs=connection
        )


def test_uuid_registration_failure_propagates(
    monkeypatch,
    recovery_module,
):
    package = types.ModuleType("psycopg2")
    extras = types.ModuleType("psycopg2.extras")

    extras.register_uuid = Mock(
        side_effect=RuntimeError("synthetic failure")
    )

    package.extras = extras

    monkeypatch.setitem(sys.modules, "psycopg2", package)
    monkeypatch.setitem(sys.modules, "psycopg2.extras", extras)

    connection = type(
        "Connection",
        (),
        {"__module__": "psycopg2.extensions"},
    )()

    with pytest.raises(RuntimeError):
        recovery_module._configure_historical_uuid_adapter(
            connection
        )
