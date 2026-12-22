"""3.2 第 3c 步：名称归一化（别名表），再对齐。

用法：
    python explore_step4.py

上一小步：字面匹配时 WBC 与 白细胞计数 是两个键，会被当作 OMIT + SPUR。
这一小步：对齐前，先用 aliases.json 把同义写法换成标准名，再按
          (record_id, 标准名) 做 merge。原始写法保留下来，方便回看。
"""
import json
import os
import sys

import pandas as pd

from explore_step1 import BASE, GOLD_DIR, PRED_DIR, flatten


def add_item_norm(df, aliases):
    """按别名表增加一列标准名；不在表里的写法原样保留。"""
    out = df.copy()
    out["item_norm"] = out["item"].map(lambda name: aliases.get(name, name))
    return out


if __name__ == "__main__":
    with open(os.path.join(BASE, "aliases.json"), encoding="utf-8") as f:
        aliases = json.load(f)

    gold = add_item_norm(flatten(GOLD_DIR), aliases)
    pred = add_item_norm(flatten(PRED_DIR), aliases)

    print("别名表:", aliases)
    print("\npred 中被别名表改写的原始写法:")
    changed = pred["item"] != pred["item_norm"]
    print(pred.loc[changed, ["record_id", "item", "item_norm"]].to_string(index=False))

    merged = pd.merge(
        gold,
        pred,
        on=["record_id", "item_norm"],
        how="outer",
        suffixes=("_gold", "_pred"),
        indicator=True,
    )

    print("\n归一化后合并形状 (行, 列):", merged.shape)
    print("\n_merge 各值:")
    print(merged["_merge"].value_counts())

    both = merged["_merge"] == "both"
    val_wrong = both & (merged["value_gold"] != merged["value_pred"])
    unit_wrong = both & (merged["unit_gold"] != merged["unit_pred"])
    print("\n归一化后按掩码计数:")
    print("VAL :", int(val_wrong.sum()))
    print("UNIT:", int(unit_wrong.sum()))
    print("OMIT:", int((merged["_merge"] == "left_only").sum()))
    print("SPUR:", int((merged["_merge"] == "right_only").sum()))

    print("\n仍未配对的行:")
    print(
        merged.loc[
            ~both,
            ["record_id", "item_gold", "item_pred", "item_norm", "_merge"],
        ].to_string(index=False)
    )

    print("\n归一化后 R005 的配对结果:")
    print(
        merged.loc[
            (merged["record_id"] == "R005") & both,
            ["item_gold", "item_pred", "value_gold", "value_pred", "unit_gold", "unit_pred"],
        ].to_string(index=False)
    )
