"""把 gold JSON 生成教学用虚构检验报告原文，并拼出一份自包含提示词。

用法：
    python make_report_texts.py

输出：
    data/reports/R001.txt ... R005.txt  给模型看的报告原文
    prompts/extract_all_reports.txt     可直接粘贴到干净模型对话的提示词

注意：
    - 报告只由 gold 生成，不包含 pred，也不包含预设错误或评分规则。
    - 报告中的项目写法 / 单位写法故意保留常见变体，用来检验名称和单位归一化。
    - 本文件只做数据表示，不改变数值。
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
GOLD_DIR = BASE / "data" / "gold"
REPORTS_DIR = BASE / "data" / "reports"
PROMPT_PATH = BASE / "prompts" / "extract_all_reports.txt"

# 原始报告里的写法：（项目显示名，单位显示名）。标准名仍在 gold 里。
DISPLAY = {
    "R001": {
        "白细胞计数": ("WBC", "×10⁹/L"),
        "血红蛋白": ("Hb", "g/L"),
        "血小板计数": ("PLT", "×10⁹/L"),
    },
    "R002": {
        "丙氨酸氨基转移酶": ("ALT", "U/L"),
        "肌酐": ("Cr", "μmol/L"),
        "血钾": ("K", "mmol/L"),
    },
    "R003": {
        "白细胞计数": ("白细胞计数", "10^9/L"),
        "血红蛋白": ("血红蛋白", "g/L"),
        "血小板计数": ("血小板计数", "10^9/L"),
    },
    "R004": {
        "总胆红素": ("TBIL", "μmol/L"),
        "直接胆红素": ("DBIL", "μmol/L"),
        "白蛋白": ("ALB", "g/L"),
    },
    "R005": {
        "白细胞计数": ("白细胞计数", "10^9/L"),
        "血红蛋白": ("HGB", "g/L"),
        "血小板计数": ("PLT", "10*9/L"),
    },
}

SEX = {"F": "女", "M": "男"}

PROMPT_HEADER = """请从下面的临床检验报告文本中提取检验结果。

要求：
1. 逐份报告提取所有检验项目，不要遗漏，也不要添加报告中不存在的项目。
2. 每项只输出 item、value、unit 三个字段。
3. item 尽量沿用报告中的写法。
4. value 必须是 JSON 数字，不能带单位，也不能写成字符串。
5. unit 照报告填写；不要输出参考区间或“提示”列。
6. 只依据下方文本，不调用工具，不读取文件，不使用外部资料。

只输出一个 JSON 对象，不要用 Markdown 代码块，不要解释或添加任何其他文字。格式如下：
{"predictions":[{"record_id":"R001","results":[{"item":"项目名","value":0,"unit":"单位"}]}]}

下方共 5 份报告，请在 predictions 中输出 5 个对象，record_id 使用每份报告的报告编号。

"""


def fmt_num(value):
    """数值显示：整数去掉 .0，小数保留原值。"""
    if float(value).is_integer():
        return str(int(value))
    return f"{float(value):g}"


def flag_of(value, low, high):
    if value > high:
        return "↑"
    if value < low:
        return "↓"
    return "—"


def build_report(rec):
    record_id = rec["record_id"]
    display = DISPLAY[record_id]

    lines = [
        f"==================== 报告 {record_id} ====================",
        "（教学用虚构检验报告）",
        f"报告编号：{record_id}",
        f"患者编号：{rec['patient_id']}",
        f"性别：{SEX[rec['sex']]}",
        f"年龄：{rec['age']}岁",
        f"标本类型：{rec['specimen']}",
        f"采集时间：{rec['collected_at'].replace('T', ' ')}",
        "",
        "检验项目 | 结果 | 单位 | 参考区间 | 提示",
        "--- | --- | --- | --- | ---",
    ]

    for result in rec["results"]:
        if result["item"] not in display:
            raise KeyError(f"{record_id} 缺少显示名映射：{result['item']}")
        display_item, display_unit = display[result["item"]]
        ref = f"{fmt_num(result['ref_low'])}–{fmt_num(result['ref_high'])}"
        flag = flag_of(result["value"], result["ref_low"], result["ref_high"])
        lines.append(
            f"{display_item} | {fmt_num(result['value'])} | "
            f"{display_unit} | {ref} | {flag}"
        )
    return "\n".join(lines)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PROMPT_PATH.parent.mkdir(parents=True, exist_ok=True)

    generated = []
    for path in sorted(GOLD_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        generated.append((rec, build_report(rec)))

    for rec, text in generated:
        (REPORTS_DIR / f"{rec['record_id']}.txt").write_text(
            text + "\n", encoding="utf-8"
        )

    reports = [text for _, text in generated]
    prompt = PROMPT_HEADER + "\n\n".join(reports) + "\n"
    PROMPT_PATH.write_text(prompt, encoding="utf-8")

    print("已生成报告：", ", ".join(p.name for p in sorted(REPORTS_DIR.glob("*.txt"))))
    print("已生成提示词：", PROMPT_PATH)
    print("报告数：", len(reports))
    print("提示词字符数：", len(prompt))


if __name__ == "__main__":
    main()
