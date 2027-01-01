"""主评测集自检：结构、分层、报告可用性，以及所有展示写法能否被评分器还原。"""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from make_eval_set import ITEMS  # noqa: E402
from run_eval import evaluate, flatten, load_aliases  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
GOLD_DIR = ROOT / "data" / "eval_set" / "gold"
REPORTS_DIR = ROOT / "data" / "eval_set" / "reports"


class EvalSetTests(unittest.TestCase):
    def test_structure_and_coverage(self):
        records = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(GOLD_DIR.glob("*.json"))
        ]
        self.assertEqual(len(records), 30)
        self.assertEqual(
            Counter(r["panel"] for r in records),
            {"血常规": 10, "生化": 10, "凝血": 10},
        )
        self.assertEqual(
            Counter(r["input_format"] for r in records),
            {"clean_table": 15, "formatted": 15},
        )
        self.assertEqual(len({r["record_id"] for r in records}), 30)
        self.assertEqual(len({r["patient_id"] for r in records}), 30)
        self.assertEqual(len({r["collected_at"] for r in records}), 30)
        self.assertTrue(all(3 <= len(r["results"]) <= 12 for r in records))
        self.assertEqual(len(list(REPORTS_DIR.glob("*.txt"))), 30)

        for record in records:
            for result in record["results"]:
                self.assertLess(result["ref_low"], result["ref_high"])
                self.assertIsInstance(result["value"], (int, float))

    def test_display_names_and_units_round_trip(self):
        records = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(GOLD_DIR.glob("*.json"))
        ]
        name_to_code = {spec["name"]: code for code, spec in ITEMS.items()}
        rows = []
        for record in records:
            for result in record["results"]:
                code = name_to_code[result["item"]]
                spec = ITEMS[code]
                if record["input_format"] == "clean_table":
                    item = spec.get("display", code)
                    unit = spec.get("clean_unit", spec["unit"])
                else:
                    item = result["item"]
                    unit = result["unit"]
                rows.append(
                    {
                        "record_id": record["record_id"],
                        "item": item,
                        "value": result["value"],
                        "unit": unit,
                    }
                )

        result = evaluate(
            flatten(GOLD_DIR),
            pd.DataFrame(rows, columns=["record_id", "item", "value", "unit"]),
            load_aliases(),
        )
        summary = result["summary"]
        self.assertEqual(
            summary["counts"],
            {"VAL": 0, "UNIT": 0, "OMIT": 0, "SPUR": 0},
        )
        self.assertEqual(summary["exact_records"], 30)


if __name__ == "__main__":
    unittest.main()
