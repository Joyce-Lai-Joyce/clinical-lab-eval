"""评分器自检：用小型对照表验证 v0.5 的四类判定与统计口径。

运行：
    python -m unittest discover -s tests -v

这些表是评分器的测试样例，不是模型输出，也不能用来报模型性能。
"""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_eval import evaluate, norm_unit  # noqa: E402


def frame(rows):
    return pd.DataFrame(rows, columns=["record_id", "item", "value", "unit"])


class EvaluateTests(unittest.TestCase):
    def test_four_error_types_and_alias(self):
        gold = frame(
            [
                ("T1", "血红蛋白", 98.0, "g/L"),
                ("T1", "白细胞计数", 12.3, "10^9/L"),
                ("T2", "血钾", 4.2, "mmol/L"),
                ("T2", "白蛋白", 41.0, "g/L"),
                ("T3", "肌酐", 88.0, "umol/L"),
                ("T3", "血小板计数", 250.0, "10^9/L"),
            ]
        )
        pred = frame(
            [
                # 数值错 + 单位错，同一行两种错误
                ("T1", "血红蛋白", 89.0, "g/dL"),
                # 别名；12.42 - 12.3 = 0.12 <= 0.123，在容差内；单位只是写法不同
                ("T1", "WBC", 12.42, "×10⁹/L"),
                # 白蛋白与 T3 正确；血钾漏项；AST 多项
                ("T2", "白蛋白", 41.0, "g/L"),
                ("T2", "天门冬氨酸氨基转移酶", 30.0, "U/L"),
                ("T3", "肌酐", 88.0, "umol/L"),
                ("T3", "血小板计数", 250.0, "10^9/L"),
            ]
        )

        result = evaluate(gold, pred, {"WBC": "白细胞计数"})
        summary = result["summary"]

        self.assertEqual(
            summary["counts"],
            {"VAL": 1, "UNIT": 1, "OMIT": 1, "SPUR": 1},
        )
        self.assertEqual(summary["error_rows"], 3)
        self.assertEqual(summary["error_records"], 2)
        self.assertEqual(summary["high_error_records"], 2)
        self.assertEqual(summary["exact_records"], 1)
        self.assertEqual(summary["records"], 3)

        detail = result["details"].set_index(["record_id", "item_norm"])
        self.assertEqual(detail.loc[("T1", "血红蛋白"), "error"], "VAL+UNIT")
        self.assertEqual(detail.loc[("T1", "白细胞计数"), "error"], "OK")
        self.assertFalse(detail.loc[("T2", "血钾"), "unit_wrong"])

    def test_tolerance_boundary_and_unit_notation(self):
        gold = frame(
            [
                ("T1", "白细胞计数", 12.3, "10^9/L"),
                ("T1", "血红蛋白", 135.0, "g/L"),
                ("T1", "血小板计数", 250.0, "10^9/L"),
            ]
        )
        pred = frame(
            [
                ("T1", "WBC", 12.42, "×10⁹/L"),
                ("T1", "血红蛋白", 135.1, "g/L"),
                ("T1", "血小板计数", 250.0, "10*9/L"),
            ]
        )

        result = evaluate(gold, pred, {"WBC": "白细胞计数"})
        summary = result["summary"]

        self.assertEqual(
            summary["counts"],
            {"VAL": 1, "UNIT": 0, "OMIT": 0, "SPUR": 0},
        )
        self.assertEqual(summary["exact_records"], 0)
        self.assertEqual(summary["high_error_records"], 1)
        detail = result["details"].set_index("item_norm")
        self.assertEqual(detail.loc["白细胞计数", "error"], "OK")
        self.assertEqual(detail.loc["血小板计数", "error"], "OK")
        self.assertEqual(detail.loc["血红蛋白", "error"], "VAL")

    def test_unit_normalization_does_not_convert_amounts(self):
        self.assertEqual(norm_unit(" ×10⁹/L "), "10^9/L")
        self.assertEqual(norm_unit("10*9/L"), "10^9/L")
        self.assertEqual(norm_unit("μmol/L"), "umol/L")
        self.assertEqual(norm_unit("10⁹/L"), "10^9/L")
        self.assertEqual(norm_unit("×10¹²/L"), "10^12/L")
        self.assertEqual(norm_unit("x10^9/L"), "10^9/L")
        self.assertEqual(norm_unit("10*12/L"), "10^12/L")
        self.assertNotEqual(norm_unit("g/dL"), norm_unit("g/L"))

    def test_context_is_record_level_and_only_notation_is_normalized(self):
        gold = frame([("T1", "A", 1.0, "U"), ("T2", "B", 2.0, "U")])
        pred = frame([("T1", "A", 1.0, "U"), ("T2", "B", 2.0, "U")])
        gold_context = pd.DataFrame(
            {
                "record_id": ["T1", "T2"],
                "patient_id": ["P1", "P2"],
                "specimen": ["EDTA抗凝全血", "血清"],
                "collected_at": ["2026-11-10T07:40", "2026-11-11T08:00"],
            }
        )
        pred_context = pd.DataFrame(
            {
                "record_id": ["T1", "T2"],
                "patient_id": ["P9", "p2"],
                "specimen": ["血清", " 血清 "],
                # T1 只是同一时间的另写法；T2 多了秒的 :00
                "collected_at": ["2026-11-10 07:40", "2026-11-11T08:00:00"],
            }
        )

        result = evaluate(
            gold, pred, gold_context=gold_context, pred_context=pred_context
        )
        summary = result["summary"]

        self.assertTrue(summary["context_checked"])
        self.assertEqual(summary["counts"]["CTX"], 1)
        self.assertEqual(summary["exact_records"], 1)
        self.assertEqual(summary["error_records"], 1)
        self.assertEqual(summary["high_error_records"], 1)
        self.assertEqual(summary["ctx_field_errors"], {
            "patient_id": 1, "specimen": 1, "collected_at": 0
        })
        ctx = result["context_details"].set_index("record_id")
        self.assertEqual(ctx.loc["T1", "wrong_fields"], "patient_id,specimen")
        self.assertFalse(ctx.loc["T2", "ctx_error"])

    def test_missing_context_field_counts_as_ctx(self):
        gold = frame([("T1", "A", 1.0, "U")])
        pred = frame([("T1", "A", 1.0, "U")])
        gold_context = pd.DataFrame(
            {
                "record_id": ["T1"],
                "patient_id": ["P1"],
                "specimen": ["血清"],
                "collected_at": ["2026-11-10T07:40"],
            }
        )
        pred_context = pd.DataFrame(
            {"record_id": ["T1"], "patient_id": ["P1"], "specimen": ["血清"]}
        )

        result = evaluate(
            gold, pred, gold_context=gold_context, pred_context=pred_context
        )
        self.assertEqual(result["summary"]["counts"]["CTX"], 1)
        self.assertEqual(result["summary"]["exact_records"], 0)

    def test_map_reclassifies_only_unique_unmatched_value_match(self):
        gold = frame(
            [
                ("T1", "WBC", 6.4, "10^9/L"),
                ("T1", "丙氨酸氨基转移酶", 35.0, "U/L"),
            ]
        )
        pred = frame(
            [
                ("T1", "WBC", 6.4, "10^9/L"),
                ("T1", "AST", 35.0, "U/L"),
            ]
        )
        result = evaluate(
            gold,
            pred,
            {"AST": "天门冬氨酸氨基转移酶"},
            detect_map=True,
        )
        summary = result["summary"]

        self.assertEqual(summary["counts"]["MAP"], 1)
        self.assertEqual(summary["counts"]["OMIT"], 0)
        self.assertEqual(summary["counts"]["SPUR"], 0)
        self.assertEqual(summary["error_records"], 1)
        self.assertEqual(summary["high_error_records"], 0)
        self.assertEqual(summary["exact_records"], 0)
        detail = result["map_details"].iloc[0]
        self.assertEqual(detail["gold_item"], "丙氨酸氨基转移酶")
        self.assertEqual(detail["pred_item"], "天门冬氨酸氨基转移酶")

    def test_map_is_not_forced_when_value_differs(self):
        gold = frame([("T1", "丙氨酸氨基转移酶", 35.0, "U/L")])
        pred = frame([("T1", "AST", 36.0, "U/L")])
        result = evaluate(
            gold,
            pred,
            {"AST": "天门冬氨酸氨基转移酶"},
            detect_map=True,
        )
        self.assertEqual(result["summary"]["counts"]["MAP"], 0)
        self.assertEqual(result["summary"]["counts"]["OMIT"], 1)
        self.assertEqual(result["summary"]["counts"]["SPUR"], 1)

    def test_name_matched_swapped_values_are_not_reclassified_as_map(self):
        gold = frame(
            [
                ("T1", "ALT", 35.0, "U/L"),
                ("T1", "AST", 20.0, "U/L"),
            ]
        )
        pred = frame(
            [
                ("T1", "ALT", 20.0, "U/L"),
                ("T1", "AST", 35.0, "U/L"),
            ]
        )
        result = evaluate(gold, pred, detect_map=True)
        self.assertEqual(result["summary"]["counts"]["MAP"], 0)
        self.assertEqual(result["summary"]["counts"]["VAL"], 2)


if __name__ == "__main__":
    unittest.main()
