"""3.2 第 3f 步：数值比较允许的误差（容差 tol）。

用法：
    python explore_step7.py

之前用 value_gold != value_pred，差一位小数也算 VAL。
v0.5 的规则（见 11 项目规格 第五节）：
    |value_gold - value_pred| <= tol  → 数值算一致
    整数结果 → tol = 0（必须完全相等）
    带小数的结果 → tol = gold 的 1%（相对容差，用 gold 作基准）
超过 tol → 记 VAL。

tol 是评测开始前就定好的规则，不是看到 pred 之后再放宽或收紧。
"""
import json
import os
import sys

import pandas as pd

from explore_step1 import BASE, GOLD_DIR, PRED_DIR, flatten
from explore_step4 import add_item_norm

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def tolerance_of(gold_value):
    """返回这个 gold 值允许的绝对误差。gold 缺失（只有 pred 的行）返回 NaN。"""
    if pd.isna(gold_value):
        return float("nan")
    if float(gold_value).is_integer():
        return 0.0
    return abs(float(gold_value)) * 0.01


if __name__ == "__main__":
    with open(os.path.join(BASE, "aliases.json"), encoding="utf-8") as f:
        aliases = json.load(f)

    gold = add_item_norm(flatten(GOLD_DIR), aliases)
    pred = add_item_norm(flatten(PRED_DIR), aliases)

    merged = pd.merge(
        gold,
        pred,
        on=["record_id", "item_norm"],
        how="outer",
        suffixes=("_gold", "_pred"),
        indicator=True,
    )

    both = merged["_merge"] == "both"
    merged["diff"] = (merged["value_gold"] - merged["value_pred"]).abs()
    merged["tol"] = merged["value_gold"].apply(tolerance_of)

    # 与旧判断对照：旧版是严格 !=
    val_wrong_strict = both & (merged["value_gold"] != merged["value_pred"])
    # 新版：差值 > 容差才算错；<= 算一致
    val_wrong = both & (merged["diff"] > merged["tol"])
    merged["val_wrong"] = val_wrong

    cols = ["record_id", "item_norm", "value_gold", "value_pred", "diff", "tol"]
    print("两边都有的行：差值、容差、是否判 VAL")
    print(merged.loc[both, cols + ["val_wrong"]].to_string(index=False))

    print("\n严格 != 判 VAL 的行数:", int(val_wrong_strict.sum()))
    print("用 tol 后判 VAL 的行数:", int(val_wrong.sum()))

    print("\n用 tol 后仍然判 VAL 的行:")
    print(
        merged.loc[val_wrong, ["record_id", "item_norm", "value_gold", "value_pred", "diff", "tol"]]
        .to_string(index=False)
    )
