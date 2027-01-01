"""把一次模型运行的回答拆成 run_eval.py 可读取的逐条 pred JSON。

用法：
    python import_model_run.py data/model_runs/<run_id>

输入：
    raw_answer.txt   模型最终回答，原样保存

输出（都在同一个 run 目录下）：
    predictions.json 按格式解析并缩进后的版本
    pred/R001.json … 每条记录一个 JSON

注意：
    - 不修改 raw_answer.txt，不替模型补充、删除或改写检验项目。
    - 仅允许去掉整段 JSON 外层的 Markdown 代码围栏；如果还有额外说明文字，
      视为解析失败，不作猜测。
    - 若 value 不是 JSON 数字，或结构缺少必需字段，报错退出，不悄悄转换。
"""
import argparse
import json
import sys
from pathlib import Path


def parse_answer(text):
    """解析模型回答；只容忍整段 JSON 被代码围栏包住的格式。"""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) < 3 or lines[-1].strip() != "```":
            raise ValueError("检测到代码围栏，但没有完整闭合；不能猜测 JSON 边界。")
        stripped = "\n".join(lines[1:-1]).strip()
    return json.loads(stripped)


def validate_and_split(data):
    """检查结构并返回 {record_id: 记录}。不修改任何检验项目。"""
    if not isinstance(data, dict) or not isinstance(data.get("predictions"), list):
        raise ValueError("顶层必须是包含 predictions 数组的 JSON 对象。")

    by_record = {}
    for record in data["predictions"]:
        if not isinstance(record, dict):
            raise ValueError("predictions 中的每个元素必须是对象。")
        record_id = record.get("record_id")
        results = record.get("results")
        if not isinstance(record_id, str) or not record_id:
            raise ValueError("record_id 必须是非空字符串。")
        if record_id in by_record:
            raise ValueError(f"record_id 重复：{record_id}")
        if not isinstance(results, list):
            raise ValueError(f"{record_id} 的 results 必须是数组。")

        seen_items = set()
        for result in results:
            if not isinstance(result, dict):
                raise ValueError(f"{record_id} 的 results 中有非对象元素。")
            missing = {"item", "value", "unit"} - set(result)
            if missing:
                raise ValueError(f"{record_id} 的结果缺少字段：{sorted(missing)}")
            if not isinstance(result["item"], str) or not result["item"]:
                raise ValueError(f"{record_id} 的 item 必须是非空字符串。")
            if not isinstance(result["unit"], str):
                raise ValueError(f"{record_id} 的 unit 必须是字符串。")
            if isinstance(result["value"], bool) or not isinstance(
                result["value"], (int, float)
            ):
                raise ValueError(
                    f"{record_id} 的 value 必须是 JSON 数字，实际为 "
                    f"{type(result['value']).__name__}：{result['value']!r}"
                )
            if result["item"] in seen_items:
                raise ValueError(f"{record_id} 中 item 重复：{result['item']}")
            seen_items.add(result["item"])

        by_record[record_id] = record

    return by_record


def main():
    parser = argparse.ArgumentParser(description="拆分一次模型运行的 pred JSON")
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    raw_path = args.run_dir / "raw_answer.txt"
    if not raw_path.exists():
        raise SystemExit(f"找不到模型原始回答：{raw_path}")

    raw_text = raw_path.read_text(encoding="utf-8")
    try:
        data = parse_answer(raw_text)
        by_record = validate_and_split(data)
    except (ValueError, json.JSONDecodeError) as exc:
        raise SystemExit(f"模型回答无法解析，未生成 pred 文件：{exc}")

    pred_dir = args.run_dir / "pred"
    pred_dir.mkdir(exist_ok=True)
    expected = {f"{record_id}.json" for record_id in by_record}
    existing = {p.name for p in pred_dir.glob("*.json")}
    extra = sorted(existing - expected)
    if extra:
        raise SystemExit(
            f"{pred_dir} 中存在不属于本次回答的文件，未写入：{extra}"
        )

    for record_id, record in by_record.items():
        (pred_dir / f"{record_id}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    (args.run_dir / "predictions.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"记录数：{len(by_record)}")
    print("记录编号：", ", ".join(sorted(by_record)))
    print("pred 文件：", pred_dir)


if __name__ == "__main__":
    main()
