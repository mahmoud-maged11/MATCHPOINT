"""Regression tests for protected publication audit reconciliation."""

import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import gold_loader as loader
from test_gold_loader import FakeClickHouse, FakePostgres


class PublicationAuditTests(unittest.TestCase):

    def setUp(self):
        self.db = "acceptance"
        self.release = "audit_r1"
        self.timestamp = datetime(2026, 12, 8, tzinfo=timezone.utc)
        self.pg = FakePostgres()

        artifacts = {
            table + loader._candidate_suffix(self.release)
            for table in loader.GOLD_TABLES
        }

        self.ch = FakeClickHouse(
            artifacts | {"__active_release"},
            pointer_values={
                "__active_release": [(self.release,)]
            },
        )

        self.ch.pointer_timestamps["__active_release"] = self.timestamp

    def repair(self):
        loader._ensure_publication_audit_locked(
            self.pg, self.ch, self.db, self.release
        )

    def assert_pointer_preserved(self):
        self.assertEqual(
            loader._pointer_release_id(
                self.ch, self.db, "__active_release"
            ),
            self.release,
        )

        self.assertFalse(any(
            command.startswith(("EXCHANGE TABLES", "RENAME TABLE", "DROP TABLE"))
            for command in self.ch.commands
        ))

    def test_missing_audit_is_repaired(self):
        self.repair()

        self.assertEqual(
            self.ch.publication_audit_rows,
            [(self.release, self.timestamp, 20, "published")],
        )
        self.assert_pointer_preserved()

    def test_repeated_repair_is_idempotent(self):
        self.repair()
        self.repair()
        self.repair()

        self.assertEqual(len(self.ch.publication_audit_rows), 1)
        self.assert_pointer_preserved()

    def test_stale_release_is_rejected(self):
        with self.assertRaises(RuntimeError):
            loader._ensure_publication_audit_locked(
                self.pg, self.ch, self.db, "stale_release"
            )

        self.assertEqual(self.ch.publication_audit_rows, [])
        self.assert_pointer_preserved()

    def test_missing_gold_artifact_is_rejected(self):
        artifact = (
            loader.GOLD_TABLES[0]
            + loader._candidate_suffix(self.release)
        )

        self.ch.tables.remove(artifact)

        with self.assertRaises(RuntimeError):
            self.repair()

        self.assertEqual(self.ch.publication_audit_rows, [])
        self.assert_pointer_preserved()

    def test_inconsistent_existing_audit_is_rejected(self):
        self.ch.publication_audit_rows.append(
            (self.release, self.timestamp, 19, "published")
        )

        with self.assertRaises(RuntimeError):
            self.repair()

        self.assertEqual(len(self.ch.publication_audit_rows), 1)
        self.assert_pointer_preserved()

    def test_duplicate_existing_audit_is_rejected(self):
        row = (self.release, self.timestamp, 20, "published")
        self.ch.publication_audit_rows.extend([row, row])

        with self.assertRaises(RuntimeError):
            self.repair()

        self.assertEqual(len(self.ch.publication_audit_rows), 2)
        self.assert_pointer_preserved()

    def test_insert_failure_preserves_active_release(self):
        with patch.object(
            self.ch, "insert",
            side_effect=RuntimeError("controlled audit failure"),
        ):
            with self.assertRaises(RuntimeError):
                self.repair()

        self.assertEqual(self.ch.publication_audit_rows, [])
        self.assert_pointer_preserved()

        self.repair()

        self.assertEqual(len(self.ch.publication_audit_rows), 1)
        self.assert_pointer_preserved()

    def test_lost_insert_acknowledgement_does_not_duplicate(self):
        original_insert = self.ch.insert

        def insert_then_fail(*args, **kwargs):
            original_insert(*args, **kwargs)
            raise RuntimeError("controlled acknowledgement loss")

        with patch.object(
            self.ch, "insert", side_effect=insert_then_fail
        ):
            with self.assertRaises(RuntimeError):
                self.repair()

        self.assertEqual(len(self.ch.publication_audit_rows), 1)

        self.repair()

        self.assertEqual(len(self.ch.publication_audit_rows), 1)
        self.assert_pointer_preserved()

    def test_missing_publication_lock_is_rejected(self):
        self.pg.lock_owned = False

        with self.assertRaises(loader.PublicationSessionLostError):
            self.repair()

        self.assertEqual(self.ch.publication_audit_rows, [])
        self.assertEqual(self.ch.commands, [])


if __name__ == "__main__":
    unittest.main()
