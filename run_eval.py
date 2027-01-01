"""run_eval.py — 临床检验抽取评测器（默认四类；可选 MAP 与记录级 CTX）

用法：
    python run_eval.py
    python run_eval.py --pred-dir data/pred --out-dir results/demo
    python run_eval.py --pred-dir path/to/model_pred --out-dir results/model_name
    python run_eval.py --gold-dir data/eval_set/gold \
        --pred-dir path/to/pred --out-dir results/name --check-context

    python run_eval.py --gold-dir data/eval_set/gold \
        --pred-dir path/to/pred --out-dir results/name --check-context --detect-map

这一版把 explore_step1~8 验证过的规则整合起来：
    读取 JSON → 拍平成表 → 名称归一化 → 按 record_id + item_norm 对齐
    → 数值容差 / 单位写法归一化 → VAL / UNIT / OMIT / SPUR → 行标签 → 记录级 exact。

注意（说清楚边界）：
    1. 默认只评 VAL / UNIT / OMIT / SPUR；--check-context 增加记录级 CTX；
       --detect-map 从未配对的 OMIT/SPUR 中按唯一的值+单位匹配保守重分类 MAP。
       MAP 是探索性的保守规则，不重判已配上的项目。
    2. 结果要结合 pred 来源解释。data/pred 是教学用手写模拟，不是真实模型性能；
       小样本模型输出也不能外推真实临床可靠性。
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
    if row.get("map_gold", False) or row.get("map_pred", False):
        return "MAP"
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


CONTEXT_FIELDS = ("patient_id", "specimen", "collected_at")


def clean_text(value):
    if pd.isna(value):
        return ""
    return str(value).strip()


def norm_patient_id(value):
    return clean_text(value).replace(" ", "").upper()


def norm_specimen(value):
    return re.sub(r"\s+", "", clean_text(value)).casefold()


def norm_collected_at(value):
    """只统一无歧义的日期时间写法；非法或非零秒值不强行当成相等。"""
    text = clean_text(value)
    if not text:
        return ""
    stamp = pd.to_datetime(text, errors="coerce")
    if pd.isna(stamp):
        return text
    if getattr(stamp, "tzinfo", None) is not None:
        stamp = stamp.tz_localize(None)
    if stamp.second == 0:
        return stamp.strftime("%Y-%m-%dT%H:%M")
    return stamp.strftime("%Y-%m-%dT%H:%M:%S")


def load_context(folder):
    """从每条记录的 JSON 抬头读取患者、标本、采集时间。"""
    rows = []
    for path in sorted(Path(folder).glob("*.json")):
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        rows.append(
            {
                "record_id": rec.get("record_id"),
                **{field: rec.get(field) for field in CONTEXT_FIELDS},
            }
        )
    return pd.DataFrame(rows, columns=["record_id", *CONTEXT_FIELDS])


def compare_contexts(gold_context, pred_context):
    """记录级上下文比对：任何字段不一致则该记录记 1 个 CTX。"""
    gold = gold_context.copy()
    pred = pred_context.copy()
    for field in CONTEXT_FIELDS:
        if field not in gold.columns:
            gold[field] = None
        if field not in pred.columns:
            pred[field] = None

    merged = pd.merge(
        gold[["record_id", *CONTEXT_FIELDS]],
        pred[["record_id", *CONTEXT_FIELDS]],
        on="record_id",
        how="inner",
        suffixes=("_gold", "_pred"),
    )

    normalizers = {
        "patient_id": norm_patient_id,
        "specimen": norm_specimen,
        "collected_at": norm_collected_at,
    }
    for field in CONTEXT_FIELDS:
        merged[f"{field}_gold_norm"] = merged[f"{field}_gold"].map(normalizers[field])
        merged[f"{field}_pred_norm"] = merged[f"{field}_pred"].map(normalizers[field])
        merged[f"{field}_wrong"] = (
            merged[f"{field}_gold_norm"] != merged[f"{field}_pred_norm"]
        )

    wrong_columns = [f"{field}_wrong" for field in CONTEXT_FIELDS]
    merged["wrong_fields"] = merged.apply(
        lambda row: ",".join(
            field for field in CONTEXT_FIELDS if row[f"{field}_wrong"]
        ),
        axis=1,
    )
    merged["ctx_error"] = merged[wrong_columns].any(axis=1)
    return merged


def find_map_pairs(merged, omit, spur, known_items):
    """在未配对项中寻找唯一的值+单位匹配，返回 (gold_index, pred_index) 列表。"""
    pairs = []
    for _, indices in merged.groupby("record_id").groups.items():
        left = [i for i in indices if omit.loc[i]]
        right = [i for i in indices if spur.loc[i]]
        edges = []
        for pred_idx in right:
            pred_name = merged.at[pred_idx, "item_norm"]
            if pred_name not in known_items:
                continue
            for gold_idx in left:
                if merged.at[gold_idx, "item_norm"] == pred_name:
                    continue
                if (
                    merged.at[gold_idx, "unit_gold_norm"]
                    != merged.at[pred_idx, "unit_pred_norm"]
                ):
                    continue
                gold_value = merged.at[gold_idx, "value_gold"]
                pred_value = merged.at[pred_idx, "value_pred"]
                if pd.isna(gold_value) or pd.isna(pred_value):
                    continue
                if abs(gold_value - pred_value) <= tolerance_of(gold_value):
                    edges.append((gold_idx, pred_idx))

        while edges:
            gold_counts = {}
            pred_counts = {}
            for gold_idx, pred_idx in edges:
                gold_counts[gold_idx] = gold_counts.get(gold_idx, 0) + 1
                pred_counts[pred_idx] = pred_counts.get(pred_idx, 0) + 1
            unique = [
                (gold_idx, pred_idx)
                for gold_idx, pred_idx in edges
                if gold_counts[gold_idx] == 1 and pred_counts[pred_idx] == 1
            ]
            if not unique:
                break
            pairs.extend(unique)
            used_gold = {gold_idx for gold_idx, _ in unique}
            used_pred = {pred_idx for _, pred_idx in unique}
            edges = [
                (gold_idx, pred_idx)
                for gold_idx, pred_idx in edges
                if gold_idx not in used_gold and pred_idx not in used_pred
            ]
    return pairs


def evaluate(
    gold,
    pred,
    aliases=None,
    gold_context=None,
    pred_context=None,
    detect_map=False,
    known_items=None,
):
    """对拍平表做四类比对；可选 MAP 与记录级 CTX。"""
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

    # MAP：只从未配对的 OMIT / SPUR 中保守重分类；两边项目名已配上的不重分类。
    map_pairs = []
    map_gold = pd.Series(False, index=merged.index)
    map_pred = pd.Series(False, index=merged.index)
    map_details = None
    if detect_map:
        if known_items is None:
            known_items = set(gold["item_norm"]) | set(aliases.values())
        map_pairs = find_map_pairs(merged, omit, spur, set(known_items))
        for gold_idx, pred_idx in map_pairs:
            map_gold.at[gold_idx] = True
            map_pred.at[pred_idx] = True
        omit = omit & ~map_gold
        spur = spur & ~map_pred
        if map_pairs:
            map_details = pd.DataFrame(
                [
                    {
                        "record_id": merged.at[gold_idx, "record_id"],
                        "gold_item": merged.at[gold_idx, "item_norm"],
                        "pred_item": merged.at[pred_idx, "item_norm"],
                        "gold_value": merged.at[gold_idx, "value_gold"],
                        "pred_value": merged.at[pred_idx, "value_pred"],
                        "gold_unit": merged.at[gold_idx, "unit_gold"],
                        "pred_unit": merged.at[pred_idx, "unit_pred"],
                    }
                    for gold_idx, pred_idx in map_pairs
                ]
            )

    merged["map_gold"] = map_gold
    merged["map_pred"] = map_pred
    has_error = val_wrong | unit_wrong | omit | spur | map_gold | map_pred
    merged["has_error"] = has_error
    merged["error"] = merged.apply(classify_row, axis=1)

    counts = {
        "VAL": int(val_wrong.sum()),
        "UNIT": int(unit_wrong.sum()),
        "OMIT": int(omit.sum()),
        "SPUR": int(spur.sum()),
    }
    if detect_map:
        counts["MAP"] = int(len(map_pairs))

    record_has_error = has_error.groupby(merged["record_id"]).any()
    high_error = val_wrong | unit_wrong | spur
    high_record = high_error.groupby(merged["record_id"]).any()

    context_details = None
    context_checked = gold_context is not None and pred_context is not None
    ctx_field_errors = {}
    if context_checked:
        context_details = compare_contexts(gold_context, pred_context)
        ctx_by_record = context_details.set_index("record_id")["ctx_error"]
        all_record_ids = record_has_error.index.union(ctx_by_record.index)
        record_has_error = (
            record_has_error.reindex(all_record_ids, fill_value=False)
            | ctx_by_record.reindex(all_record_ids, fill_value=False)
        )
        high_record = (
            high_record.reindex(all_record_ids, fill_value=False)
            | ctx_by_record.reindex(all_record_ids, fill_value=False)
        )
        counts["CTX"] = int(context_details["ctx_error"].sum())
        ctx_field_errors = {
            field: int(context_details[f"{field}_wrong"].sum())
            for field in CONTEXT_FIELDS
        }

    exact_records = int((~record_has_error).sum())
    error_records = int(record_has_error.sum())
    high_error_records = int(high_record.sum())

    summary = {
        "records": int(len(record_has_error)),
        "gold_fields": int(len(gold)),
        "pred_fields": int(len(pred)),
        "aligned_rows": int(len(merged)),
        "error_rows": int(has_error.sum()),
        "error_records": error_records,
        "high_error_records": high_error_records,
        "exact_records": exact_records,
        "context_checked": context_checked,
        "map_checked": bool(detect_map),
        "ctx_field_errors": ctx_field_errors,
        "counts": counts,
    }
    return {
        "summary": summary,
        "details": merged,
        "context_details": context_details,
        "map_details": map_details,
    }


def print_summary(result):
    summary = result["summary"]
    details = result["details"]
    counts = summary["counts"]

    active_labels = ["VAL", "UNIT", "OMIT", "SPUR"]
    if "MAP" in counts:
        active_labels.append("MAP")
    if "CTX" in counts:
        active_labels.append("CTX")
    print(f"项目一评测器（本版：{len(active_labels)} 类规则：{' / '.join(active_labels)}）")
    print(
        f"记录 {summary['records']} 条；"
        f"gold 项目 {summary['gold_fields']} 个；"
        f"pred 项目 {summary['pred_fields']} 个"
    )
    error_line = (
        f"错误：VAL={counts['VAL']}  UNIT={counts['UNIT']}  "
        f"OMIT={counts['OMIT']}  SPUR={counts['SPUR']}"
    )
    if "CTX" in counts:
        error_line += f"  CTX={counts['CTX']}"
    if "MAP" in counts:
        error_line += f"  MAP={counts['MAP']}"
    print(error_line)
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

    if result["context_details"] is not None:
        ctx = result["context_details"]
        ctx_cols = [
            "record_id", "patient_id_gold", "patient_id_pred",
            "specimen_gold", "specimen_pred",
            "collected_at_gold", "collected_at_pred",
            "wrong_fields",
        ]
        print("\n有上下文错的记录：")
        wrong_ctx = ctx.loc[ctx["ctx_error"], ctx_cols]
        print(wrong_ctx.to_string(index=False) if len(wrong_ctx) else "（无）")
        print("CTX 口径：记录级，一条记录患者/标本/时间任一不一致记 1 个 CTX。")

    if result["map_details"] is not None:
        print("\n被重分类为 MAP 的未配对项目：")
        print(result["map_details"].to_string(index=False))
        print("MAP 口径：只从 OMIT / SPUR 中唯一的值+单位匹配重分类；不在已配上的项目间重判。")

    unchecked = []
    if not summary["context_checked"]:
        unchecked.append("CTX（--check-context）")
    if not summary["map_checked"]:
        unchecked.append("MAP（--detect-map）")
    if unchecked:
        print("\n本轮未评价：" + "、".join(unchecked) + "。")
    print("边界：结果要结合 pred 来源解释；手写模拟或小样本基线不等于真实模型的整体性能。")


def main(argv=None):
    parser = argparse.ArgumentParser(description="临床检验抽取评测器")
    parser.add_argument("--gold-dir", type=Path, default=GOLD_DIR)
    parser.add_argument("--pred-dir", type=Path, default=PRED_DIR)
    parser.add_argument("--aliases", type=Path, default=ALIASES_PATH)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument(
        "--check-context",
        action="store_true",
        help="同时检查记录级 patient_id / specimen / collected_at（CTX）",
    )
    parser.add_argument(
        "--detect-map",
        action="store_true",
        help="把 OMIT/SPUR 中唯一的值+单位匹配保守重分类为 MAP",
    )
    args = parser.parse_args(argv)

    context_args = {}
    if args.check_context:
        context_args = {
            "gold_context": load_context(args.gold_dir),
            "pred_context": load_context(args.pred_dir),
        }
    result = evaluate(
        flatten(args.gold_dir),
        flatten(args.pred_dir),
        load_aliases(args.aliases),
        detect_map=args.detect_map,
        **context_args,
    )
    print_summary(result)

    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        detail_path = args.out_dir / "details.csv"
        summary_path = args.out_dir / "summary.json"
        result["details"].to_csv(detail_path, index=False, encoding="utf-8-sig")
        if result["context_details"] is not None:
            context_path = args.out_dir / "context_details.csv"
            result["context_details"].to_csv(
                context_path, index=False, encoding="utf-8-sig"
            )
            print(f"\n已写入：{context_path}")
        if result["map_details"] is not None:
            map_path = args.out_dir / "map_details.csv"
            result["map_details"].to_csv(
                map_path, index=False, encoding="utf-8-sig"
            )
            print(f"\n已写入：{map_path}")
        summary_path.write_text(
            json.dumps(result["summary"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"\n已写入：{detail_path}")
        print(f"已写入：{summary_path}")


if __name__ == "__main__":
    main()
