"""run_eval.py — 项目一 v0.5：临床检验抽取评测器（四类规则）

用法：
    python run_eval.py
    python run_eval.py --pred-dir data/pred --out-dir results/demo
    python run_eval.py --pred-dir path/to/model_pred --out-dir results/model_name

这一版把 explore_step1~8 验证过的规则整合起来：
    读取 JSON → 拍平成表 → 名称归一化 → 按 record_id + item_norm 对齐
    → 数值容差 / 单位写法归一化 → VAL / UNIT / OMIT / SPUR → 行标签 → 记录级 exact。

注意（说清楚边界）：
    1. 只有四类错误。MAP（名称映射错）和 CTX（上下文错）尚未实现。
    2. data/pred 是教学用的手写模拟输出。这里的结果只验证“评分器能否识别
       已知错误”，不是真实模型的性能，不能写进报告当作模型错误率。
    3. 四类错误总数由各自布尔掩码求和；error 列只是逐行展示，复合错误
       例如 "VAL+UNIT" 不能被 value_counts() 拆回两类。
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import pandas as pd

# 让中文在 Windows 终端里正常显示（配合 chcp 65001 使用）
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(__file__).resolve().parent
GOLD_DIR = BASE / "data" / "gold"
PRED_DIR = BASE / "data" / "pred"
ALIASES_PATH = BASE / "aliases.json"


def flatten(folder):
    """读 folder 下所有 .json，每个检验项目变成一行，返回 DataFrame。"""
    rows = []
    for path in sorted(Path(folder).glob("*.json")):
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        for result in rec["results"]:
            rows.append(
                {
                    "record_id": rec["record_id"],
                    "item": result["item"],
                    "value": result["value"],
                    "unit": result["unit"],
                }
            )
    return pd.DataFrame(rows, columns=["record_id", "item", "value", "unit"])


def load_aliases(path=ALIASES_PATH):
    """读取名称别名表；文件不存在时返回空表。"""
    if not Path(path).exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def add_item_norm(df, aliases):
    """按别名表增加标准名 item_norm；不在表里的写法原样保留。"""
    out = df.copy()
    out["item_norm"] = out["item"].map(lambda name: aliases.get(name, name))
    return out


def norm_unit(unit):
    """统一单位写法，不做量纲换算。"""
    if not unit:
        return ""
    s = str(unit).strip().replace(" ", "").replace("×", "x")
    s = s.replace("μ", "u").replace("µ", "u")
    s = s.replace("x10^", "10^")
    s = re.sub(r"x10(?=[⁰¹²³⁴⁵⁶⁷⁸⁹])", "10", s)
    s = re.sub(
        r"10([⁰¹²³⁴⁵⁶⁷⁸⁹]+)",
        lambda m: "10^" + m.group(1).translate(
            str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
        ),
        s,
    )
    s = re.sub(r"10\*(\d+)", r"10^\1", s)
    return s


def tolerance_of(gold_value):
    """整数结果 tol=0；小数结果 tol=abs(gold)*1%。gold 缺失时返回 NaN。"""
    if pd.isna(gold_value):
        return float("nan")
    if float(gold_value).is_integer():
        return 0.0
    return abs(float(gold_value)) * 0.01


def classify_row(row):
    """把一行对齐结果变成可读状态标签。四类总数不从这个标签统计。"""
    if row["_merge"] == "left_only":
        return "OMIT"
    if row["_merge"] == "right_only":
        return "SPUR"
    codes = []
    if row["val_wrong"]:
        codes.append("VAL")
    if row["unit_wrong"]:
        codes.append("UNIT")
    return "+".join(codes) if codes else "OK"


def evaluate(gold, pred, aliases=None):
    """对两张已拍平的表做四类比对，返回汇总与逐行明细。"""
    aliases = aliases or {}
    gold = add_item_norm(gold, aliases)
    pred = add_item_norm(pred, aliases)

    merged = pd.merge(
        gold,
        pred,
        on=["record_id", "item_norm"],
        how="outer",
        suffixes=("_gold", "_pred"),
        indicator=True,
    )

    both = merged["_merge"] == "both"
    omit = merged["_merge"] == "left_only"
    spur = merged["_merge"] == "right_only"

    merged["value_diff"] = (merged["value_gold"] - merged["value_pred"]).abs()
    merged["tol"] = merged["value_gold"].map(tolerance_of)
    merged["unit_gold_norm"] = merged["unit_gold"].fillna("").map(norm_unit)
    merged["unit_pred_norm"] = merged["unit_pred"].fillna("").map(norm_unit)

    # 只有两边都配上（both）才比较字段，避免把缺失值误判成 VAL / UNIT。
    val_wrong = both & (merged["value_diff"] > merged["tol"])
    unit_wrong = both & (merged["unit_gold_norm"] != merged["unit_pred_norm"])
    merged["val_wrong"] = val_wrong
    merged["unit_wrong"] = unit_wrong

    has_error = val_wrong | unit_wrong | omit | spur
    merged["has_error"] = has_error
    merged["error"] = merged.apply(classify_row, axis=1)

    counts = {
        "VAL": int(val_wrong.sum()),
        "UNIT": int(unit_wrong.sum()),
        "OMIT": int(omit.sum()),
        "SPUR": int(spur.sum()),
    }

    record_has_error = has_error.groupby(merged["record_id"]).any()
    exact_records = int((~record_has_error).sum())
    error_records = int(record_has_error.sum())
    high_error = val_wrong | unit_wrong | spur
    high_error_records = int(high_error.groupby(merged["record_id"]).any().sum())

    summary = {
        "records": int(len(record_has_error)),
        "gold_fields": int(len(gold)),
        "pred_fields": int(len(pred)),
        "aligned_rows": int(len(merged)),
        "error_rows": int(has_error.sum()),
        "error_records": error_records,
        "high_error_records": high_error_records,
        "exact_records": exact_records,
        "counts": counts,
    }
    return {"summary": summary, "details": merged}


def print_summary(result):
    summary = result["summary"]
    details = result["details"]
    counts = summary["counts"]

    print("项目一 v0.5（四类规则，非完整六类）")
    print(
        f"记录 {summary['records']} 条；"
        f"gold 项目 {summary['gold_fields']} 个；"
        f"pred 项目 {summary['pred_fields']} 个"
    )
    print(
        f"错误：VAL={counts['VAL']}  UNIT={counts['UNIT']}  "
        f"OMIT={counts['OMIT']}  SPUR={counts['SPUR']}"
    )
    print(
        f"有错项目行 {summary['error_rows']} / {summary['aligned_rows']}；"
        f"有错记录 {summary['error_records']} / {summary['records']}；"
        f"含高严重度错误的记录 {summary['high_error_records']} / {summary['records']}；"
        f"整条完全正确 {summary['exact_records']} / {summary['records']}"
    )

    cols = [
        "record_id", "item_norm", "_merge",
        "value_gold", "value_pred", "unit_gold", "unit_pred", "error",
    ]
    print("\n有错的项目行：")
    wrong_rows = details.loc[
        details["has_error"],
        [c for c in cols if c in details.columns],
    ].sort_values(["record_id", "item_norm"])
    print(wrong_rows.to_string(index=False) if len(wrong_rows) else "（无）")
    print(
        "\n边界：MAP / CTX 尚未实现。结果要结合 pred 来源解释；"
        "手写模拟或小样本基线不等于真实模型的整体性能。"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="临床检验抽取评测器 v0.5（四类规则）")
    parser.add_argument("--gold-dir", type=Path, default=GOLD_DIR)
    parser.add_argument("--pred-dir", type=Path, default=PRED_DIR)
    parser.add_argument("--aliases", type=Path, default=ALIASES_PATH)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    result = evaluate(
        flatten(args.gold_dir),
        flatten(args.pred_dir),
        load_aliases(args.aliases),
    )
    print_summary(result)

    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        detail_path = args.out_dir / "details.csv"
        summary_path = args.out_dir / "summary.json"
        result["details"].to_csv(detail_path, index=False, encoding="utf-8-sig")
        summary_path.write_text(
            json.dumps(result["summary"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"\n已写入：{detail_path}")
        print(f"已写入：{summary_path}")


if __name__ == "__main__":
    main()
