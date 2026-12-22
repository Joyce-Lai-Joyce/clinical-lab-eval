"""3.2 第 3a 步：配对之后，逐字段看值 / 单位是否一致。

用法：
    python explore_step3.py

上一小步：merge 把 gold 和 pred 并排放；both 只表示“键配上了”。
这一小步：对 both 的行，列与列比较，得到 True/False，再用它筛出不一致的行。

注意：这里先按字面严格比较（没有容差、没有单位归一化），
      归一化和容差是后面要做的。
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

    merged = pd.merge(
        gold,
        pred,
        on=["record_id", "item"],
        how="outer",
        suffixes=("_gold", "_pred"),
        indicator=True,
    )

    paired = merged[merged["_merge"] == "both"].copy()
    print("配成对的行数:", len(paired))

    # 两个列直接比较 → 一行一个 True/False 的 Series（布尔掩码）
    value_wrong = paired["value_gold"] != paired["value_pred"]
    unit_wrong = paired["unit_gold"] != paired["unit_pred"]

    print("\nvalue_wrong 前 5 行:")
    print(value_wrong.head().to_string(index=False))

    print("\n数值不一致的行:")
    print(
        paired.loc[value_wrong, ["record_id", "item", "value_gold", "value_pred"]]
        .to_string(index=False)
    )
    print("数值不一致的行数:", int(value_wrong.sum()))

    print("\n单位不一致的行:")
    print(
        paired.loc[unit_wrong, ["record_id", "item", "unit_gold", "unit_pred"]]
        .to_string(index=False)
    )
    print("单位不一致的行数:", int(unit_wrong.sum()))
