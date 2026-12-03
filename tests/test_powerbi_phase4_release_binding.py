import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import powerbi_phase4_release_binding as binding
from tools.powerbi_phase4_release_binding import (
    BindingError,
    Change,
    _read_snapshot,
    _top_level_in,
    _transform_partition,
    _transform_release_metadata,
    _validate_parameter,
    apply_changes,
)


PARAMETER = 'expression pPinnedReleaseId = "" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'


def partition_text(table: str, *, crlf: bool = False, quoted_chain: bool = False) -> str:
    newline = "\r\n" if crlf else "\n"
    chain = '            #"Removed Columns" = Table.RemoveColumns(Navigation, {"title"}),\n            #"Final Step" = #"Removed Columns"\n' if quoted_chain and not crlf else ''
    if crlf and quoted_chain:
        chain = '            #"Removed Columns" = Table.RemoveColumns(Navigation, {"title"}),\r\n            #"Final Step" = #"Removed Columns"\r\n'
    final = '#"Final Step"' if quoted_chain else 'Navigation'
    return (
        f"table {table}{newline}"
        f"    partition p = m{newline}"
        f"        mode: import{newline}"
        f"        source ={newline}"
        f"            let{newline}"
        f"                Connector = ExistingConnector,{newline}"
        f"                Navigation = Connector{{[Name=\"{table}\", Kind=\"Table\"]}}[Data],{newline}"
        f"{chain}"
        f"            in{newline}"
        f"                {final}{newline}"
    )


class ReleaseBindingTests(unittest.TestCase):
    def test_parameter_metadata_is_semantically_validated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "expressions.tmdl"
            path.write_text(PARAMETER, encoding="utf-8")
            _validate_parameter(_read_snapshot(path))

    def test_parameter_presence_without_required_metadata_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "expressions.tmdl"
            path.write_text('expression pPinnedReleaseId = ""\n', encoding="utf-8")
            with self.assertRaises(BindingError) as error:
                _validate_parameter(_read_snapshot(path))
            self.assertEqual(error.exception.reason_code, "parameter_metadata_missing")

    def test_standard_and_quoted_transform_chains_preserve_source_and_downstream_steps(self) -> None:
        for quoted_chain in (False, True):
            with self.subTest(quoted_chain=quoted_chain):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "vw_fct_opportunities.tmdl"
                    original = partition_text("vw_fct_opportunities", quoted_chain=quoted_chain)
                    path.write_text(original, encoding="utf-8")
                    change = _transform_partition(_read_snapshot(path), "vw_fct_opportunities")
                    self.assertEqual(change.replacement_count, 1)
                    updated = change.new_data.decode("utf-8")
                    self.assertIn('NameIdentifier = "vw_fct_opportunities"', updated)
                    self.assertIn('Name=NameIdentifier & "__release_" & ReleaseId', updated)
                    self.assertIn("ExistingConnector", updated)
                    if quoted_chain:
                        self.assertIn('#"Final Step"', updated)

    def test_missing_or_ambiguous_navigation_fails_closed(self) -> None:
        for text, reason in (
            (partition_text("vw_fct_opportunities").replace("            in\n", "", 1), "missing_m_in_marker"),
            (partition_text("vw_other"), "navigation_identifier_missing_or_ambiguous"),
            (partition_text("vw_fct_opportunities").replace('Name="vw_fct_opportunities"', 'Name="vw_fct_opportunities"], Extra=[Name="vw_fct_opportunities"', 1), "navigation_identifier_missing_or_ambiguous"),
        ):
            with self.subTest(reason=reason):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "partition.tmdl"
                    path.write_text(text, encoding="utf-8")
                    with self.assertRaises(BindingError) as error:
                        _transform_partition(_read_snapshot(path), "vw_fct_opportunities")
                    self.assertEqual(error.exception.reason_code, reason)

    def test_encoding_bom_and_line_endings_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partition.tmdl"
            original = partition_text("vw_dim_sources", crlf=True).encode("utf-8-sig")
            path.write_bytes(original)
            change = _transform_partition(_read_snapshot(path), "vw_dim_sources")
            self.assertTrue(change.new_data.startswith(b"\xef\xbb\xbf"))
            payload = change.new_data[3:]
            self.assertIn(b"\r\n", payload)
            self.assertNotIn(b"\n", payload.replace(b"\r\n", b""))
            self.assertIn(b"ExistingConnector", payload)

    def test_release_metadata_uses_pinned_release_in_existing_validation_shape(self) -> None:
        text = (
            "table vw_active_release_info\n"
            "    partition p = m\n"
            "        mode: import\n"
            "        source =\n"
            "            let\n"
            "                Source = ExistingConnector,\n"
            "                vw_active_release_info_Table = Source,\n"
            "                ValidReleaseRows = Table.SelectRows(vw_active_release_info_Table, each [release_id] <> null and [status] = \"published\" and Number.From([table_count]) = 20),\n"
            "                ValidatedRelease = if Table.RowCount(ValidReleaseRows) <> 1 then error \"invalid\" else Table.Buffer(ValidReleaseRows)\n"
            "            in\n"
            "                ValidatedRelease\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "vw_active_release_info.tmdl"
            path.write_text(text, encoding="utf-8")
            change = _transform_release_metadata(_read_snapshot(path))
            updated = change.new_data.decode("utf-8")
            self.assertIn("Text.Trim(Text.From([release_id])) = ReleaseId", updated)
            self.assertIn("pPinnedReleaseId", updated)

    def test_m_escaped_quotes_do_not_corrupt_in_marker_validation(self) -> None:
        expression = (
            'let\n'
            '    Message = "quoted ""release"" marker",\n'
            '    Result = 1\n'
            'in\n'
            '    Result\n'
        )
        self.assertGreaterEqual(_top_level_in(expression), 0)

    def test_fingerprint_is_checked_before_any_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partition.tmdl"
            path.write_text(partition_text("vw_dim_sources"), encoding="utf-8")
            change = _transform_partition(_read_snapshot(path), "vw_dim_sources")
            path.write_text(partition_text("vw_dim_sources").replace("ExistingConnector", "ChangedConnector"), encoding="utf-8")
            with self.assertRaises(BindingError) as error:
                apply_changes([change])
            self.assertEqual(error.exception.reason_code, "original_fingerprint_changed")

    def test_partial_write_failure_rolls_back_all_replaced_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.tmdl"
            second = Path(directory) / "second.tmdl"
            first.write_text("first", encoding="utf-8")
            second.write_text("second", encoding="utf-8")
            changes = [
                Change(first, "first", hashlib.sha256(first.read_bytes()).hexdigest(), 1, b"new-first"),
                Change(second, "second", hashlib.sha256(second.read_bytes()).hexdigest(), 1, b"new-second"),
            ]
            calls = {"count": 0}

            def failing_replace(source: str, target: str) -> None:
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("injected")
                Path(target).write_bytes(Path(source).read_bytes())

            with self.assertRaises(BindingError) as error:
                apply_changes(changes, replace=failing_replace)
            self.assertEqual(error.exception.reason_code, "staged_write_rolled_back")
            self.assertEqual(first.read_bytes(), b"first")
            self.assertEqual(second.read_bytes(), b"second")

    def test_fingerprint_is_rechecked_after_staging_before_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partition.tmdl"
            path.write_text("original", encoding="utf-8")
            change = Change(path, "partition", hashlib.sha256(path.read_bytes()).hexdigest(), 1, b"replacement")
            original_replace = lambda source, target: Path(target).write_bytes(Path(source).read_bytes())
            real_stage = binding._stage

            def stage_and_mutate(stage_path: Path, data: bytes) -> Path:
                staged = real_stage(stage_path, data)
                stage_path.write_text("changed-after-staging", encoding="utf-8")
                return staged

            with self.assertRaises(BindingError) as error:
                with patch("tools.powerbi_phase4_release_binding._stage", side_effect=stage_and_mutate):
                    apply_changes([change], replace=original_replace)
            self.assertEqual(error.exception.reason_code, "original_fingerprint_changed")
            self.assertEqual(path.read_bytes(), b"changed-after-staging")

    def test_rollback_does_not_overwrite_concurrent_modification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.tmdl"
            second = Path(directory) / "second.tmdl"
            first.write_bytes(b"first")
            second.write_bytes(b"second")
            changes = [
                Change(first, "first", hashlib.sha256(first.read_bytes()).hexdigest(), 1, b"new-first"),
                Change(second, "second", hashlib.sha256(second.read_bytes()).hexdigest(), 1, b"new-second"),
            ]
            calls = {"count": 0}

            def failing_replace(source: str, target: str) -> None:
                calls["count"] += 1
                if calls["count"] == 2:
                    first.write_bytes(b"concurrent-change")
                    raise OSError("injected")
                Path(target).write_bytes(Path(source).read_bytes())

            with self.assertRaises(BindingError) as error:
                apply_changes(changes, replace=failing_replace)
            self.assertEqual(error.exception.reason_code, "rollback_conflict")
            self.assertEqual(first.read_bytes(), b"concurrent-change")
            self.assertEqual(second.read_bytes(), b"second")


if __name__ == "__main__":
    unittest.main()
