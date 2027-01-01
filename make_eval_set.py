"""生成 30 条主评测集（R006–R035）：血常规 / 生化 / 凝血各 10 条。

用法：
    python make_eval_set.py

输出：
    data/eval_set/gold/R006.json ... R035.json
    data/eval_set/reports/R006.txt ... R035.txt
    data/eval_set/manifest.json
    prompts/extract_eval_set.txt

设计：
    - 3 类 × 2 种输入形式 × 5 条 = 30 条；R001–R005 是试跑集，不计入主评测。
    - 数值是教学用虚构数据；参考区间按性别区分（Hb、RBC、HCT、肌酐）。
    - 干净表格与分段报告两种格式同时存在；名称和单位有常见写法变体。
    - 本脚本不读取任何模型输出，也不包含预埋错误。
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
GOLD_DIR = BASE / "data" / "eval_set" / "gold"
REPORTS_DIR = BASE / "data" / "eval_set" / "reports"
MANIFEST_PATH = BASE / "data" / "eval_set" / "manifest.json"
PROMPT_PATH = BASE / "prompts" / "extract_eval_set.txt"
PROMPT_CTX_PATH = BASE / "prompts" / "extract_eval_set_ctx.txt"

# ref：普通项目为 (low, high)；性别相关项目为 {"M": ..., "F": ...}。
ITEMS = {
    "WBC": {"name": "白细胞计数", "unit": "10^9/L", "clean_unit": "×10⁹/L", "ref": (3.5, 9.5)},
    "RBC": {"name": "红细胞计数", "unit": "10^12/L", "clean_unit": "×10¹²/L", "ref": {"M": (4.3, 5.8), "F": (3.8, 5.1)}},
    "HGB": {"name": "血红蛋白", "unit": "g/L", "ref": {"M": (130, 175), "F": (115, 150)}},
    "HCT": {"name": "血细胞比容", "unit": "L/L", "ref": {"M": (0.40, 0.50), "F": (0.35, 0.45)}},
    "MCV": {"name": "平均红细胞体积", "unit": "fL", "ref": (82, 100)},
    "MCH": {"name": "平均红细胞血红蛋白含量", "unit": "pg", "ref": (27, 34)},
    "MCHC": {"name": "平均红细胞血红蛋白浓度", "unit": "g/L", "ref": (316, 354)},
    "PLT": {"name": "血小板计数", "unit": "10^9/L", "clean_unit": "×10⁹/L", "ref": (125, 350)},
    "ALT": {"name": "丙氨酸氨基转移酶", "unit": "U/L", "ref": (7, 40)},
    "AST": {"name": "天门冬氨酸氨基转移酶", "unit": "U/L", "ref": (13, 35)},
    "TBIL": {"name": "总胆红素", "unit": "μmol/L", "ref": (3.4, 20.5)},
    "DBIL": {"name": "直接胆红素", "unit": "μmol/L", "ref": (0, 6.8)},
    "ALB": {"name": "白蛋白", "unit": "g/L", "ref": (40, 55)},
    "Cr": {"name": "肌酐", "unit": "μmol/L", "ref": {"M": (57, 97), "F": (41, 73)}},
    "Urea": {"name": "尿素", "unit": "mmol/L", "ref": (2.6, 7.5)},
    "K": {"name": "血钾", "unit": "mmol/L", "ref": (3.5, 5.3)},
    "Na": {"name": "血钠", "unit": "mmol/L", "ref": (137, 147)},
    "Cl": {"name": "血氯", "unit": "mmol/L", "ref": (99, 110)},
    "GLU": {"name": "葡萄糖", "unit": "mmol/L", "ref": (3.9, 6.1)},
    "PT": {"name": "凝血酶原时间", "unit": "s", "ref": (11, 14)},
    "APTT": {"name": "活化部分凝血活酶时间", "unit": "s", "ref": (25, 37)},
    "FIB": {"name": "纤维蛋白原", "unit": "g/L", "ref": (2.0, 4.0)},
    "TT": {"name": "凝血酶时间", "unit": "s", "ref": (14, 21)},
    "DD": {"name": "D-二聚体", "unit": "mg/L FEU", "display": "D-Dimer", "ref": (0, 0.5)},
}

SPECIMEN = {
    "血常规": "EDTA抗凝全血",
    "生化": "血清",
    "凝血": "枸橼酸钠抗凝血浆",
}

# 顺序固定：每个面板 5 条干净表格 + 5 条分段格式。
CASES = [
    # 血常规
    {"panel": "血常规", "input_format": "clean_table", "sex": "F", "age": 34,
     "values": {"WBC": 6.4, "RBC": 4.35, "HGB": 128, "HCT": 0.39, "MCV": 89.7, "MCH": 29.4, "MCHC": 328, "PLT": 245}},
    {"panel": "血常规", "input_format": "clean_table", "sex": "F", "age": 41,
     "values": {"WBC": 5.7, "RBC": 3.65, "HGB": 92, "HCT": 0.28, "MCV": 76.7, "MCH": 25.2, "PLT": 382}},
    {"panel": "血常规", "input_format": "clean_table", "sex": "M", "age": 58,
     "values": {"WBC": 14.6, "RBC": 4.80, "HGB": 149, "HCT": 0.44, "MCV": 91.7, "PLT": 290}},
    {"panel": "血常规", "input_format": "clean_table", "sex": "F", "age": 26,
     "values": {"WBC": 6.9, "HGB": 127, "PLT": 58, "MCV": 89, "MCHC": 337}},
    {"panel": "血常规", "input_format": "clean_table", "sex": "M", "age": 68,
     "values": {"WBC": 4.2, "RBC": 3.24, "HGB": 112, "HCT": 0.35, "MCV": 108, "MCH": 34.6, "MCHC": 320, "PLT": 132}},
    {"panel": "血常规", "input_format": "formatted", "sex": "M", "age": 45,
     "values": {"WBC": 5.9, "RBC": 4.95, "HGB": 157, "HCT": 0.46, "MCV": 92.9, "PLT": 238}},
    {"panel": "血常规", "input_format": "formatted", "sex": "F", "age": 30,
     "values": {"WBC": 6.3, "RBC": 3.92, "HGB": 97, "HCT": 0.30, "MCV": 76.0, "MCH": 24.7, "MCHC": 323, "PLT": 310}},
    {"panel": "血常规", "input_format": "formatted", "sex": "F", "age": 52,
     "values": {"WBC": 18.1, "HGB": 129, "PLT": 365}},
    {"panel": "血常规", "input_format": "formatted", "sex": "M", "age": 60,
     "values": {"WBC": 8.2, "RBC": 4.65, "HGB": 143, "HCT": 0.43, "PLT": 526}},
    {"panel": "血常规", "input_format": "formatted", "sex": "M", "age": 70,
     "values": {"WBC": 2.4, "RBC": 2.85, "HGB": 86, "HCT": 0.26, "MCV": 91.2, "MCH": 30.2, "MCHC": 331, "PLT": 42}},
    # 生化
    {"panel": "生化", "input_format": "clean_table", "sex": "M", "age": 52,
     "values": {"ALT": 24, "AST": 21, "TBIL": 12.6, "DBIL": 3.1, "ALB": 46}},
    {"panel": "生化", "input_format": "clean_table", "sex": "F", "age": 38,
     "values": {"ALT": 128, "AST": 94, "TBIL": 26.4, "DBIL": 9.2, "ALB": 39, "GLU": 5.8}},
    {"panel": "生化", "input_format": "clean_table", "sex": "M", "age": 63,
     "values": {"ALT": 42, "AST": 38, "TBIL": 48.2, "DBIL": 28.6, "ALB": 38}},
    {"panel": "生化", "input_format": "clean_table", "sex": "F", "age": 29,
     "values": {"Cr": 62, "Urea": 4.8, "K": 4.1, "Na": 141, "Cl": 104, "GLU": 5.2}},
    {"panel": "生化", "input_format": "clean_table", "sex": "M", "age": 71,
     "values": {"Cr": 186, "Urea": 12.8, "K": 5.8, "Na": 135, "Cl": 97, "GLU": 5.6}},
    {"panel": "生化", "input_format": "formatted", "sex": "F", "age": 46,
     "values": {"ALT": 18, "AST": 20, "TBIL": 10.2, "DBIL": 2.8, "ALB": 43}},
    {"panel": "生化", "input_format": "formatted", "sex": "M", "age": 44,
     "values": {"ALT": 96, "AST": 64, "TBIL": 18.9, "DBIL": 4.0, "ALB": 44, "GLU": 6.8}},
    {"panel": "生化", "input_format": "formatted", "sex": "M", "age": 55,
     "values": {"Cr": 78, "Urea": 5.9, "K": 4.4, "Na": 142, "Cl": 103, "GLU": 5.3}},
    {"panel": "生化", "input_format": "formatted", "sex": "F", "age": 68,
     "values": {"Cr": 142, "Urea": 10.4, "K": 6.1, "Na": 134, "Cl": 101}},
    {"panel": "生化", "input_format": "formatted", "sex": "F", "age": 31,
     "values": {"K": 3.0, "Na": 139, "Cl": 101, "GLU": 5.1, "Cr": 58}},
    # 凝血
    {"panel": "凝血", "input_format": "clean_table", "sex": "M", "age": 50,
     "values": {"PT": 12.1, "APTT": 30.5, "FIB": 2.9, "TT": 16.8, "DD": 0.21}},
    {"panel": "凝血", "input_format": "clean_table", "sex": "F", "age": 62,
     "values": {"PT": 18.6, "APTT": 38.2, "FIB": 3.0, "TT": 17.0, "DD": 0.32}},
    {"panel": "凝血", "input_format": "clean_table", "sex": "M", "age": 35,
     "values": {"PT": 16.2, "APTT": 44.5, "FIB": 1.4, "TT": 22.9, "DD": 3.8}},
    {"panel": "凝血", "input_format": "clean_table", "sex": "F", "age": 47,
     "values": {"PT": 12.8, "APTT": 31.0, "FIB": 3.3, "TT": 17.4, "DD": 1.85}},
    {"panel": "凝血", "input_format": "clean_table", "sex": "M", "age": 59,
     "values": {"PT": 12.2, "APTT": 30.8, "FIB": 3.5, "TT": 25.4, "DD": 0.28}},
    {"panel": "凝血", "input_format": "formatted", "sex": "F", "age": 33,
     "values": {"PT": 11.6, "APTT": 29.2, "FIB": 2.6, "TT": 15.9, "DD": 0.15}},
    {"panel": "凝血", "input_format": "formatted", "sex": "M", "age": 66,
     "values": {"PT": 17.1, "APTT": 41.3, "FIB": 1.8, "TT": 21.8, "DD": 2.6}},
    {"panel": "凝血", "input_format": "formatted", "sex": "F", "age": 54,
     "values": {"PT": 15.2, "APTT": 32.8, "FIB": 3.1, "TT": 16.9, "DD": 0.25}},
    {"panel": "凝血", "input_format": "formatted", "sex": "M", "age": 41,
     "values": {"PT": 12.6, "APTT": 33.7, "FIB": 3.4, "TT": 17.8, "DD": 0.41}},
    {"panel": "凝血", "input_format": "formatted", "sex": "F", "age": 28,
     "values": {"PT": 12.9, "APTT": 31.8, "FIB": 3.2, "TT": 16.4, "DD": 0.68}},
]

# prompt 只包含报告与输出格式，不含 gold 或评分规则。
PROMPT_HEADER = """请从下面的临床检验报告文本中提取检验结果。

要求：
1. 逐份报告提取所有检验项目，不要遗漏，也不要添加报告中不存在的项目。
2. 每项只输出 item、value、unit 三个字段。
3. item 尽量沿用报告中的写法。
4. value 必须是 JSON 数字，不能带单位，也不能写成字符串。
5. unit 照报告填写；不要输出参考区间或“提示”列。
6. 只依据下方文本，不调用工具，不读取文件，不使用外部资料。

只输出一个 JSON 对象，不要用 Markdown 代码块，不要解释或添加任何其他文字。格式如下：
{"predictions":[{"record_id":"R006","results":[{"item":"项目名","value":0,"unit":"单位"}]}]}

下方共 30 份报告，请在 predictions 中输出 30 个对象，record_id 使用每份报告的报告编号。

"""

PROMPT_HEADER_CTX = """请从下面的临床检验报告文本中提取检验结果及其记录级信息。

要求：
1. 逐份报告提取所有检验项目，不要遗漏，也不要添加报告中不存在的项目。
2. 每份报告输出一个对象，必须包含 record_id、patient_id、specimen、collected_at、results。
3. results 中每项只输出 item、value、unit 三个字段。
4. item 尽量沿用报告中的写法。
5. value 必须是 JSON 数字，不能带单位，也不能写成字符串。
6. unit 照报告填写；不要输出参考区间或“提示”列。
7. patient_id 使用报告中的患者编号；specimen 按报告原文的标本类型；collected_at 按报告原文的采集时间，写成“YYYY-MM-DD HH:MM”。
8. 只依据下方文本，不调用工具，不读取文件，不使用外部资料。

只输出一个 JSON 对象，不要用 Markdown 代码块，不要解释或添加任何其他文字。格式如下：
{"predictions":[{"record_id":"R006","patient_id":"P006","specimen":"标本类型","collected_at":"YYYY-MM-DD HH:MM","results":[{"item":"项目名","value":0,"unit":"单位"}]}]}

下方共 30 份报告，请在 predictions 中输出 30 个对象，record_id 使用每份报告的报告编号。

"""


def fmt_num(value):
    if float(value).is_integer():
        return str(int(value))
    return f"{float(value):g}"


def reference(item, sex):
    ref = ITEMS[item]["ref"]
    return ref[sex] if isinstance(ref, dict) else ref


def flag_of(value, low, high):
    if value > high:
        return "↑"
    if value < low:
        return "↓"
    return "—"


def base_record(index, case, base_date):
    record_id = f"R{index + 6:03d}"
    patient_id = f"P{index + 6:03d}"
    panel = case["panel"]
    collected = base_date + timedelta(days=index)
    times = ["07:40", "08:05", "08:30", "09:15", "10:20", "13:40"]
    return {
        "record_id": record_id,
        "patient_id": patient_id,
        "sex": case["sex"],
        "age": case["age"],
        "specimen": SPECIMEN[panel],
        "collected_at": collected.strftime("%Y-%m-%d") + "T" + times[index % len(times)],
        "panel": panel,
        "input_format": case["input_format"],
        "results": [
            {
                "item": ITEMS[code]["name"],
                "value": value,
                "unit": ITEMS[code]["unit"],
                "ref_low": reference(code, case["sex"])[0],
                "ref_high": reference(code, case["sex"])[1],
            }
            for code, value in case["values"].items()
        ],
    }


def render_clean(record):
    lines = [
        f"==================== 报告 {record['record_id']} ====================",
        "（教学用虚构检验报告）",
        f"报告编号：{record['record_id']}",
        f"患者编号：{record['patient_id']}",
        f"性别：{'女' if record['sex'] == 'F' else '男'}",
        f"年龄：{record['age']}岁",
        f"标本类型：{record['specimen']}",
        f"采集时间：{record['collected_at'].replace('T', ' ')}",
        f"检验类别：{record['panel']}",
        "",
        "检验项目 | 结果 | 单位 | 参考区间 | 提示",
        "--- | --- | --- | --- | ---",
    ]
    for result in record["results"]:
        code = next(code for code, spec in ITEMS.items() if spec["name"] == result["item"])
        spec = ITEMS[code]
        display = spec.get("display", code)
        unit = spec.get("clean_unit", spec["unit"])
        flag = flag_of(result["value"], result["ref_low"], result["ref_high"])
        lines.append(
            f"{display} | {fmt_num(result['value'])} | {unit} | "
            f"{fmt_num(result['ref_low'])}–{fmt_num(result['ref_high'])} | {flag}"
        )
    return "\n".join(lines)


def render_formatted(record):
    lines = [
        "──────────────────────── 检验报告（教学用虚构数据） ────────────────────────",
        f"报告编号：{record['record_id']}    检验类别：{record['panel']}",
        f"患者编号：{record['patient_id']}    性别：{'女' if record['sex'] == 'F' else '男'}    年龄：{record['age']}岁",
        f"标本：{record['specimen']}",
        f"采集时间：{record['collected_at'].replace('T', ' ')}",
        "",
        "【检验结果】",
    ]
    for number, result in enumerate(record["results"], start=1):
        flag = flag_of(result["value"], result["ref_low"], result["ref_high"])
        lines.extend(
            [
                f"{number}. {result['item']}",
                f"   结果：{fmt_num(result['value'])} {result['unit']}",
                f"   参考区间：{fmt_num(result['ref_low'])}–{fmt_num(result['ref_high'])}",
                f"   提示：{flag}",
            ]
        )
    lines.extend(
        [
            "",
            "──────────────────────── 报告结束 ────────────────────────",
            "（本报告为虚构教学数据，非真实患者报告）",
        ]
    )
    return "\n".join(lines)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if len(CASES) != 30:
        raise SystemExit(f"需要 30 条，实际 {len(CASES)} 条")

    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PROMPT_PATH.parent.mkdir(parents=True, exist_ok=True)

    base_date = datetime(2026, 11, 10)
    manifest = []
    reports = []
    for index, case in enumerate(CASES):
        record = base_record(index, case, base_date)
        (GOLD_DIR / f"{record['record_id']}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        report_text = (
            render_clean(record)
            if record["input_format"] == "clean_table"
            else render_formatted(record)
        )
        (REPORTS_DIR / f"{record['record_id']}.txt").write_text(
            report_text + "\n", encoding="utf-8"
        )
        manifest.append(
            {
                "record_id": record["record_id"],
                "patient_id": record["patient_id"],
                "panel": record["panel"],
                "input_format": record["input_format"],
                "n_items": len(record["results"]),
            }
        )
        reports.append(report_text)

    MANIFEST_PATH.write_text(
        json.dumps({"records": manifest}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    PROMPT_PATH.write_text(
        PROMPT_HEADER + "\n\n".join(reports) + "\n", encoding="utf-8"
    )
    PROMPT_CTX_PATH.write_text(
        PROMPT_HEADER_CTX + "\n\n".join(reports) + "\n", encoding="utf-8"
    )

    print("主评测集记录数：", len(manifest))
    for panel in ["血常规", "生化", "凝血"]:
        subset = [m for m in manifest if m["panel"] == panel]
        print(f"  {panel}：{len(subset)} 条，项目数 {min(m['n_items'] for m in subset)}–{max(m['n_items'] for m in subset)}")
    print("提示词：", PROMPT_PATH)
    print("提示词字符数：", len(PROMPT_PATH.read_text(encoding="utf-8")))
    print("CTX 提示词：", PROMPT_CTX_PATH)


if __name__ == "__main__":
    main()
