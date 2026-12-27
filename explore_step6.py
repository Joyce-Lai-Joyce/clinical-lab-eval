"""3.2 第 3e 步：一行一个错误标签，得到完整的逐行错误清单。

用法：
    python explore_step6.py

3d 里每一类错误是一个单独的布尔列；查看和交付时，我们希望每行只看一列
`error` 就知道它是什么状态：OK / VAL / UNIT / OMIT / SPUR。
一行也可能同时有两种错误（例如数值不同 + 单位不同），所以标签用 "+" 连接。

新工具：
    df.apply(函数, axis=1) —— 把每一行（一个 Series）交给函数处理。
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


def classify(row):
    """输入一行（Series），返回这一行的状态标签。"""
    codes = []
    if row["_merge"] == "left_only":
        codes.append("OMIT")
    elif row["_merge"] == "right_only":
        codes.append("SPUR")
    else:  # both：键已配上，逐字段比
        if row["value_gold"] != row["value_pred"]:
            codes.append("VAL")
        if row["unit_gold"] != row["unit_pred"]:
            codes.append("UNIT")
    return "+".join(codes) if codes else "OK"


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

    # 对每一行调用 classify；返回值成为新的 error 列
    merged["error"] = merged.apply(classify, axis=1)

    print("逐行错误清单:")
    print(
        merged[["record_id", "item_norm", "error"]]
        .sort_values(["record_id", "item_norm"])
        .to_string(index=False)
    )

    # 注意：这里不要用 merged["error"].value_counts() 当四类错误总数。
    # 一行可能是 "VAL+UNIT"，value_counts() 会把它当成一个独立的字符串类别。
    # 各类错误的总数用 explore_step5.py 里各自的布尔掩码 .sum() 计算。
