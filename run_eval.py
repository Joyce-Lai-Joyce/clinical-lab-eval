"""run_eval.py — 项目一 v0.1：手写模拟 + 逐字段比对

用法：
    python run_eval.py

读 data/gold/ 与 data/pred/ 下同名 JSON，逐记录、逐项目比对，打印错误清单。
v0.1 只做：记录对齐 + 项目对齐（按完整名称）+ 数值 / 单位 / 漏项 / 补值。
名称归一化（白细胞计数/WBC）、flag 比对、指标统计放在 v0.5（pandas 版）。

今天这节在造项目一的哪一块：
    v0.1 —— 评测脚本的最小骨架（能跑出「哪条记录、哪个项目、错在哪」）。
"""
import glob
import json
import os
import sys

# 让中文在 Windows 终端里正常显示（配合 chcp 65001 使用）
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = os.path.dirname(os.path.abspath(__file__))
GOLD_DIR = os.path.join(BASE, "data", "gold")
PRED_DIR = os.path.join(BASE, "data", "pred")


def load_records(folder):
    """读一个目录下所有 .json，返回 {record_id: 记录}。"""
    records = {}
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        records[rec["record_id"]] = rec
    return records


def norm_unit(unit):
    """单位归一化：去空格、×→x、10*9→10^9。v0.1 只处理这几种写法。"""
    if not unit:
        return ""
    s = unit.strip().replace(" ", "").replace("×", "x")
    s = s.replace("x10⁹", "10^9").replace("10*9", "10^9")
    return s


def flag_of(value, ref_low, ref_high):
    """按数值与参考范围算 flag（↑ / ↓ / 正常）。flag 是推导量，不存文件。"""
    if value < ref_low:
        return "↓"
    if value > ref_high:
        return "↑"
    return "正常"


def compare_value(gold_value, pred_value):
    """返回 None（对）或错误代码 "VAL"（数值错）。

    TODO（学员）：现在 tol = 1e-9（等于要求完全相等）。
    请把它改成 0.01，保存后重跑 `python run_eval.py`，观察结果有没有变化。
    """
    tol = 0.01
    if abs(gold_value - pred_value) > tol:
        return "VAL"
    return None


def main():
    gold = load_records(GOLD_DIR)
    pred = load_records(PRED_DIR)

    total_fields = 0
    exact_records = 0
    counts = {"OMIT": 0, "SPUR": 0, "VAL": 0, "UNIT": 0}

    for rid in sorted(gold):
        g = gold[rid]
        p = pred.get(rid)
        print(f"\n== {rid} ==")

        if p is None:
            print("  [OMIT] 整条记录缺失")
            counts["OMIT"] += len(g["results"])
            total_fields += len(g["results"])
            continue

        g_items = {r["item"]: r for r in g["results"]}
        p_items = {r["item"]: r for r in p["results"]}
        record_ok = True

        for name, gr in g_items.items():
            total_fields += 1
            pr = p_items.get(name)
            if pr is None:
                print(f"  [OMIT] {name}: 报告里有，AI 没抽到")
                counts["OMIT"] += 1
                record_ok = False
                continue

            errors = []
            e = compare_value(gr["value"], pr["value"])
            if e:
                errors.append(e)
                counts[e] += 1
            if norm_unit(gr["unit"]) != norm_unit(pr["unit"]):
                errors.append("UNIT")
                counts["UNIT"] += 1

            flag = flag_of(pr["value"], gr["ref_low"], gr["ref_high"])
            if errors:
                record_ok = False
                print(
                    f"  [{','.join(errors)}] {name}: "
                    f"gold={gr['value']} {gr['unit']} vs pred={pr['value']} {pr['unit']}  ({flag})"
                )
            else:
                print(f"  [OK]   {name}: {gr['value']} {gr['unit']}  ({flag})")

        for name in p_items:
            if name not in g_items:
                print(f"  [SPUR] {name}: 报告里没有，AI 自己编的")
                counts["SPUR"] += 1
                record_ok = False

        if record_ok:
            exact_records += 1

    print("\n===== 汇总 =====")
    print(f"记录数: {len(gold)}   字段数: {total_fields}   整条全对: {exact_records}")
    print(
        f"错误：VAL(数值)={counts['VAL']}  UNIT(单位)={counts['UNIT']}  "
        f"OMIT(漏项)={counts['OMIT']}  SPUR(补值)={counts['SPUR']}"
    )
    print("提示：v0.1 还没做名称归一化（白细胞计数/WBC）和指标统计，v0.5 再上。")


if __name__ == "__main__":
    main()
