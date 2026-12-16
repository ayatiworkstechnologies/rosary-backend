"""Synthetic failure matrix for the frozen historical MySQL signature."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import bootstrap_historical_mysql as bootstrap


class Inspector:
    def __init__(self, signature): self.signature = signature
    def get_table_names(self): return list(self.signature)
    def get_columns(self, table): return self.signature[table]["columns"]
    def get_pk_constraint(self, table): return self.signature[table]["pk"]
    def get_indexes(self, table): return self.signature[table]["indexes"]
    def get_unique_constraints(self, table): return self.signature[table]["unique"]
    def get_foreign_keys(self, table): return self.signature[table]["foreign"]


class HistoricalSignatureTests(unittest.TestCase):
    def setUp(self):
        self.expected = json.loads(bootstrap.SIGNATURE.read_text())

    def assert_rejected(self, mutate):
        actual = copy.deepcopy(self.expected)
        mutate(actual)
        with tempfile.TemporaryDirectory() as directory:
            signature = Path(directory) / "signature.json"
            signature.write_text(json.dumps(self.expected))
            with patch.object(bootstrap, "SIGNATURE", signature), patch.object(bootstrap, "inspect", return_value=Inspector(actual)):
                with self.assertRaises(SystemExit): bootstrap._validate(object(), "")

    def test_rejects_table_column_and_primary_key_mismatches(self):
        for mutate in (
            lambda s: s.pop("users"), lambda s: s.__setitem__("unexpected", copy.deepcopy(s["users"])), lambda s: s["users"]["columns"].pop(),
            lambda s: s["users"].__setitem__("pk", {"constrained_columns": [], "name": None}),
            lambda s: s["users"]["columns"][0].__setitem__("type", "BIGINT"),
            lambda s: s["users"]["columns"][0].__setitem__("nullable", True),
            lambda s: s["users"]["columns"][0].__setitem__("autoincrement", False),
        ):
            with self.subTest(mutate=mutate): self.assert_rejected(mutate)

    def test_rejects_defaults_indexes_unique_and_foreign_key_mismatches(self):
        for mutate in (
            lambda s: s["attendance"]["columns"][-1].__setitem__("default", None),
            lambda s: s["users"]["indexes"].pop(),
            lambda s: s["exam_schedules"]["unique"][0].__setitem__("column_names", list(reversed(s["exam_schedules"]["unique"][0]["column_names"]))),
            lambda s: s["exam_schedules"]["unique"].pop(),
            lambda s: s["attendance"]["foreign"][0].__setitem__("referred_table", "wrong"),
            lambda s: s["attendance"]["foreign"][0]["options"].__setitem__("ondelete", "SET NULL"),
            lambda s: s["attendance"]["foreign"][0]["options"].__setitem__("onupdate", "CASCADE"),
        ):
            with self.subTest(mutate=mutate): self.assert_rejected(mutate)
