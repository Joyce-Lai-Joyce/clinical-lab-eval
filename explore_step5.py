"""3.2 第 3d 步：把项目级判断汇总成“整条记录是否全对”。

用法：
    python explore_step5.py

3a~3c 解决了：一行（一个项目）有没有错、是什么错。
项目要的 exact_records 是记录级：一条记录里只要有一项出错（或漏/多），
这条记录就不算“整条完全正确”。

这一小步学 groupby：
    Series.groupby(分组依据).any()
意思是：把行按 record_id 分组，每组 .any() → 只要有一个 True 就是 True。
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
    val_wrong = both & (merged["value_gold"] != merged["value_pred"])
    unit_wrong = both & (merged["unit_gold"] != merged["unit_pred"])
    omit = merged["_merge"] == "left_only"
    spur = merged["_merge"] == "right_only"

    # 一行有任何一种错误 → True
    has_error = val_wrong | unit_wrong | omit | spur

    print("字段级错误数:")
    print("VAL :", int(val_wrong.sum()))
    print("UNIT:", int(unit_wrong.sum()))
    print("OMIT:", int(omit.sum()))
    print("SPUR:", int(spur.sum()))
    print("总项目行数:", len(merged), " 有错的行数:", int(has_error.sum()))

    detail_cols = [
        "record_id", "item_gold", "item_pred",
        "value_gold", "value_pred", "unit_gold", "unit_pred",
    ]
    print("\n按错误类型列出的项目行:")
    for name, mask in [
        ("VAL", val_wrong), ("UNIT", unit_wrong),
        ("OMIT", omit), ("SPUR", spur),
    ]:
        print(f"\n[{name}] {int(mask.sum())} 行")
        if mask.any():
            print(merged.loc[mask, detail_cols].to_string(index=False))

    # 把每行 has_error 按 record_id 分组；.any()：组内至少一个 True → True
    record_has_error = has_error.groupby(merged["record_id"]).any()

    print("\n每条记录是否有错（True = 该条至少有一行出错）:")
    print(record_has_error.to_string())

    exact_records = int((~record_has_error).sum())
    print("\n整条完全正确的记录数:", exact_records, "/", len(record_has_error))
