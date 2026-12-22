"""3.2 第 1 步：把嵌套 JSON 拍平成 pandas 表（DataFrame）。

用法：
    python explore_step1.py

为什么要有这一步：
    v0.1 的数据是嵌套的：一个文件一条记录，记录里 results 是一个列表。
    pandas 擅长“一张表”：一行一个检验项目，一列一个字段。
    拍平后，后面的对齐、筛选、分组、统计指标都好做。
"""
import glob
import json
import os
import sys

import pandas as pd

# 让中文在 Windows 终端里正常显示（配合 chcp 65001）
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = os.path.dirname(os.path.abspath(__file__))
GOLD_DIR = os.path.join(BASE, "data", "gold")
PRED_DIR = os.path.join(BASE, "data", "pred")


def flatten(folder):
    """读 folder 下所有 .json，每个检验项目变成一行，返回 DataFrame。"""
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        for r in rec["results"]:                 # 每条记录里循环 3 个项目
            row = {
                "record_id": rec["record_id"],
                "item": r["item"],
                "value": r["value"],
                "unit": r["unit"],
            }
            if "ref_low" in r:                   # 只有 gold 有参考范围
                row["ref_low"] = r["ref_low"]
                row["ref_high"] = r["ref_high"]
            rows.append(row)                     # 每个项目一行
    return pd.DataFrame(rows)


if __name__ == "__main__":
    gold = flatten(GOLD_DIR)
    pred = flatten(PRED_DIR)

    print("gold 表形状 (行, 列):", gold.shape)
    print(gold.head())
    print()
    print("pred 表形状 (行, 列):", pred.shape)
    print(pred.head())
    print()
    print("gold 的列:", list(gold.columns))
    print("pred 的列:", list(pred.columns))
