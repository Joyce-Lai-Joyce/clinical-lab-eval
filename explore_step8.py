"""3.2 第 3g 步：单位写法归一化（只管写法，不做单位换算）。

用法：
    python explore_step8.py

同一个单位可能有多种写法：10^9/L、×10⁹/L、10*9/L。
这些只是字符串不同，应先归一化再比，否则会错记 UNIT。
但 g/L 与 g/dL 是不同单位（不是写法不同），不能归一成同一个。

复用 v0.1 的 norm_unit：去空格、×→x、x10⁹→10^9、10*9→10^9。
"""
import json
import os
import sys

import pandas as pd

from explore_step1 import BASE, GOLD_DIR, PRED_DIR, flatten
from explore_step4 import add_item_norm
from run_eval import norm_unit

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


if __name__ == "__main__":
    print("写法归一化示例:")
    for a, b in [
        ("10^9/L", "×10⁹/L"),
        ("10^9/L", "10*9/L"),
        ("mmol/L", "mmol / L"),
        ("g/L", "g/dL"),
    ]:
        print(f"  {a!r:12} vs {b!r:12} → {norm_unit(a)!r} vs {norm_unit(b)!r}")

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

    # 对两列单位分别套同一个归一化函数（空字符串供缺失行使用）
    merged["unit_gold_norm"] = merged["unit_gold"].fillna("").map(norm_unit)
    merged["unit_pred_norm"] = merged["unit_pred"].fillna("").map(norm_unit)

    unit_wrong_raw = both & (merged["unit_gold"] != merged["unit_pred"])
    unit_wrong = both & (merged["unit_gold_norm"] != merged["unit_pred_norm"])

    cols = ["record_id", "item_norm", "unit_gold", "unit_pred", "unit_gold_norm", "unit_pred_norm"]
    print("\n单位不一致的行（原始写法比较）:")
    print(merged.loc[unit_wrong_raw, cols].to_string(index=False))
    print("原始写法判 UNIT 行数:", int(unit_wrong_raw.sum()))

    print("\n单位不一致的行（归一化后比较）:")
    print(merged.loc[unit_wrong, cols].to_string(index=False))
    print("归一化后判 UNIT 行数:", int(unit_wrong.sum()))
