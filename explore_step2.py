"""3.2 第 2 步：按 (record_id, item) 两级对齐 gold 与 pred。

用法：
    python explore_step2.py

为什么要有这一步：
    第 1 步把两张表拍平后，它们还是各排各的。
    要对同一项做比较，先要把“同一条记录、同一个项目”的两个行配成一对。
    pandas 用 merge：给两边一个共同的对齐键，再把同一个键的行并排放。
"""
import sys

import pandas as pd

from explore_step1 import GOLD_DIR, PRED_DIR, flatten

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


if __name__ == "__main__":
    gold = flatten(GOLD_DIR)
    pred = flatten(PRED_DIR)

    # 对齐键 = ["record_id", "item"]；两边都有这个键的行，才配成一对。
    merged = pd.merge(
        gold,
        pred,
        on=["record_id", "item"],
        how="outer",
        suffixes=("_gold", "_pred"),
        indicator=True,
    )

    print("合并后的形状 (行, 列):", merged.shape)
    print("\n_merge 这一列各值的行数:")
    print(merged["_merge"].value_counts())
    print("\n没有配成对的行:")
    print(merged[merged["_merge"] != "both"][["record_id", "item", "_merge"]].to_string(index=False))
    print("\n配成对的行（看 gold / pred 的字段是否并排在同一行）:")
    print(merged[merged["_merge"] == "both"].head().to_string(index=False))
