from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import gold_loader
import provision_serving_views as provisioner


@pytest.mark.parametrize("collision", [False, True])
def test_isolated_serving_installs_only_missing_aliases(monkeypatch, collision):
    pg, ch = Mock(), Mock()
    pg.cursor.return_value.__enter__ = Mock()
    pg.cursor.return_value.__exit__ = Mock(return_value=False)
    pg.cursor.return_value.__enter__.return_value.fetchone.return_value = (
        provisioner.ISOLATED_POSTGRES, "on",
    )
    for name in ("_verify_postgres_session", "assert_expected_active_release", "_assert_release_tables_available"):
        monkeypatch.setattr(gold_loader, name, Mock())
    monkeypatch.setattr(gold_loader, "_publication_lock", lambda _: nullcontext())
    monkeypatch.setattr(provisioner.serving, "load_contract", lambda: {"vw_test": {"value": "String"}})
    monkeypatch.setattr(provisioner.serving, "build_serving_definitions", lambda *args: {"vw_test": "SELECT 'x' AS value"})
    ch.query.side_effect = [
        SimpleNamespace(result_rows=[("vw_test",)] if collision else []),
        SimpleNamespace(column_names=["value"]),
        SimpleNamespace(first_row=(1,)),
        SimpleNamespace(first_row=(1,)),
    ]
    if collision:
        with pytest.raises(ValueError, match="already exist"):
            provisioner.provision_isolated_active_views(pg, ch, provisioner.ISOLATED_SOURCE, "release")
        ch.command.assert_not_called()
    else:
        provisioner.provision_isolated_active_views(pg, ch, provisioner.ISOLATED_SOURCE, "release")
        ch.command.assert_called_once_with(
            f"CREATE VIEW `{provisioner.ISOLATED_SOURCE}`.`vw_test` AS SELECT 'x' AS value"
        )
