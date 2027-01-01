# Clinical Lab Extraction Eval Pack

面向临床检验结果抽取的评测包：虚构检验报告 + 金标准 JSON + 自动比对 + 评测报告。

## 当前状态（2027-01-01）

- 5 条虚构记录，每条 3 个检验项目。
- `run_eval.py` 已整合为 **v0.5 四类规则**：`VAL`、`UNIT`、`OMIT`、`SPUR`。
- 已做名称别名归一化、数值容差、单位写法归一化、记录级 exact 汇总。
- **尚未实现** `MAP`、`CTX`，也**尚未接入真实模型**。
- 当前 `data/pred/` 是教学用的手写模拟输出。这里的计数只说明评分器能识别已知错误，**不是模型性能**。

## 运行

```powershell
python run_eval.py
```

读取 `data/gold/` 和 `data/pred/`，打印四类错误计数与逐行错误清单。

运行另一组预测（例如以后某个真实模型的输出），并把结果文件写到指定目录：

```powershell
python run_eval.py --pred-dir path/to/model_pred --out-dir results/model_name
```

会生成：

- `details.csv`：逐行对齐结果、错误掩码与错误标签；
- `summary.json`：记录数、字段数、四类计数、exact_records 等汇总。

评分器自检：

```powershell
python -m unittest discover -s tests -v
```

## 预测 JSON 格式

每个模型输出文件应是一个 `.json`，结构如下：

```json
{
  "record_id": "R001",
  "results": [
    {"item": "白细胞计数", "value": 12.3, "unit": "10^9/L"}
  ]
}
```

金标准（`data/gold/`）另外含患者信息、标本、采集时间及参考范围；当前四类规则**不评价这些上下文字段**。

## 文件

- `data/gold/`：金标准
- `data/pred/`：当前用于验证评分器的手写模拟输出
- `aliases.json`：检验项目名称别名表
- `run_eval.py`：评测器 v0.5（四类规则）
- `explore_step1.py` 至 `explore_step8.py`：构造评测器的教学探索脚本
- `tests/`：评分器自检
- `REPORT.md`：待接入真实模型并扩充数据后编写

## 边界

这还不是完整的项目一 v1.0。要形成可信的测评结论，还需要 30–50 条更多样的虚构记录、MAP / CTX、真实模型输出、人工核对以及明确写在报告里的局限。
