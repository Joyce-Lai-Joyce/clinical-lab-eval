# Clinical Lab Extraction Eval Pack

面向临床检验结果抽取的评测包：虚构检验报告 + 金标准 JSON + 自动比对 + 评测报告。

## 当前状态（2027-01-01）

- 现有 **35 条**虚构记录：R001–R005 是试跑集，**R006–R035 是 30 条主评测集**（血常规 / 生化 / 凝血各 10 条；每类含干净表格与分段格式各 5 条）。
- 四类规则阶段报告已完成：`REPORT.md`（30/30 天花板结果 + 边界与局限）。
- `run_eval.py` 默认评四类规则：`VAL`、`UNIT`、`OMIT`、`SPUR`；加 `--check-context` 后增加记录级 `CTX`。
- 已做名称别名归一化、数值容差、单位写法归一化、记录级 exact 汇总。
- **尚未实现** `MAP`；`CTX` 已完成第一次自动化运行，五类错误均为 0、30/30 条全对。30 条主评测集已完成四类规则阶段评测（与教学会话同一 `deepseek-flash`，30/30 条全对）。
- 当前 `data/pred/` 是教学用的手写模拟输出。这里的计数只说明评分器能识别已知错误，**不是模型性能**。
- 2027-01-01 已做首次真实模型试跑：DSH 聊天模式，与教学会话相同的 `deepseek-flash`，无联网搜索；5 条干净文本表格，15/15 个检验项目、5/5 条记录全部一致。这是**同一模型在干净上下文中的简单基线**，不是不同模型对比或完整评测。

## 运行

```powershell
python run_eval.py
```

读取 `data/gold/` 和 `data/pred/`，打印四类错误计数与逐行错误清单。

对 30 条主评测集评分（真实输出就绪后）：

```powershell
python run_eval.py --gold-dir data/eval_set/gold --pred-dir path/to/pred --out-dir results/<run_id>
```

若这份 pred 带 `patient_id`、`specimen`、`collected_at`，还需评分 `CTX`：

```powershell
python run_eval.py --gold-dir data/eval_set/gold --pred-dir path/to/pred --out-dir results/<run_id> --check-context
```

运行另一组预测（例如以后某个真实模型的输出），并把结果文件写到指定目录：

```powershell
python run_eval.py --pred-dir path/to/model_pred --out-dir results/model_name
```

会生成：

- `details.csv`：逐行对齐结果、错误掩码与错误标签；
- `summary.json`：记录数、字段数、四类计数、exact_records 等汇总。
- 加 `--check-context` 时还会有 `context_details.csv`（患者/标本/时间逐字段对照）和记录级 `CTX` 计数。

评分器自检：

```powershell
python -m unittest discover -s tests -v
```

## 试跑集（5 条）

- `data/reports/R001.txt` 到 `R005.txt`：给模型看的教学用虚构报告原文；
- `prompts/extract_all_reports.txt`：包含全部 5 份报告与输出格式的自包含提示词；
- 提示词需粘贴到**干净、没有文件或代码工具访问权限的普通模型对话**中。模型只看到提示词，不应看到 gold 或评分规则；
- 模型回复应原样保存，再用 `run_eval.py` 评分。若回复格式不符合 JSON，应记录为格式失败，不能替模型改写内容；
- 重新生成报告与提示词：`python make_report_texts.py`。

这 5 份是干净文本表格的**基线试跑**，用于走通“真实模型输出 → 自动评分”的流程，不代表完整 benchmark。当前四类评分器不检查患者、标本、时间或异常提示列。

### 第一次试跑

- 原始回答：`data/model_runs/2027-01-01_dsh_chat/raw_answer.txt`
- 来源：DSH 聊天模式；与教学会话相同的 `deepseek-flash`；学员确认未联网搜索；具体模型版本号未记录；
- 解析与评分：`python import_model_run.py data/model_runs/2027-01-01_dsh_chat`，再用 `run_eval.py --pred-dir .../pred`；
- 结果：15 个 gold 项目对齐 15 个 pred 项目，四类错误均为 0，整条完全正确 5/5；
- 解释边界：输入是干净表格，每份只有 3 项，模型只需按表提取，因此这是简单基线；不能据此宣称模型在真实报告上可靠。

## 主评测集（30 条，R006–R035）

- 评测方案：`EVAL_PROTOCOL.md` v1.0；
- 金标准：`data/eval_set/gold/`；
- 报告原文：`data/eval_set/reports/`；
- 元数据与分层：`data/eval_set/manifest.json`；
- 自包含提示词：`prompts/extract_eval_set.txt`；
- 生成脚本：`python make_eval_set.py`（报告与 gold 来自同一数据规格，不包含模型输出）；
- 自检：`python -m unittest discover -s tests -v`，检查 30 条结构、分层，以及所有展示名称/单位能被评分器还原。

### 主评测集首次运行（2027-01-01）

- 来源：DSH 聊天模式，同一 `deepseek-flash`，无联网搜索、无工具调用；
- 原始回答：`data/model_runs/2027-01-01_dsh_chat_eval30/raw_answer.txt`；
- 评分：169 个 gold 项目对齐 169 个 pred 项目；**VAL 0 / UNIT 0 / OMIT 0 / SPUR 0；整条完全正确 30/30；高严重度错误记录 0/30**；
- 模型输出中有 87 个项目的名称写法与 gold 不同、14 个单位写法不同，经别名与单位归一化后全部对应；
- 解释：30 条全部正确的**天花板结果**。按 `EVAL_PROTOCOL.md` v1.0 停止，不继续加难；不能据此声称模型在真实医院报告上可靠。

## CTX 扩展（第一次自动化运行完成）

- 方案：`EVAL_PROTOCOL_CTX.md` v1.0；
- 提示词：`prompts/extract_eval_set_ctx.txt`（同一批 30 份报告，新增患者编号、标本类型、采集时间要求）；
- 模型输出每份记录需含：`record_id`、`patient_id`、`specimen`、`collected_at`、`results`；
- `CTX` 为记录级：任一字段与 gold 不一致记 1 个 CTX；同一条记录三个字段都错也只记 1 个；
- 单独归一化患者编号大小写/空格、标本空白、时间格式（`YYYY-MM-DD HH:MM` 与 ISO 的 T、`:00` 秒）；不做语义推断；
- 运行结果：`data/model_runs/2027-01-01_subagent_ctx_eval30/`；`VAL 0 / UNIT 0 / OMIT 0 / SPUR 0 / CTX 0`，整条完全正确 30/30；患者、标本、时间字段错误均为 0；
- **执行差异**：为免学员反复复制，本轮由教师用独立子代理（standard preset）自动执行；会话记录显示只读取了干净工作区的 `PROMPT.txt` 一次，无其他工具调用、无联网；不是上一轮的 DSH 聊天模式，应按“自动化复测”解读，不是严格同条件对照；
- 未改写已完成的四类阶段报告；CTX 结果与解释边界见 `run_meta.json` 与 `score_summary.json`。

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

金标准（`data/eval_set/gold/`）另外含患者信息、标本、采集时间及参考范围；四类规则不评价这些上下文字段，`--check-context` 才评价 `CTX`。运行 CTX 版本时，每条 pred 顶层还应包含：

```json
{"patient_id": "P006", "specimen": "EDTA抗凝全血", "collected_at": "2026-11-10 07:40"}
```

## 文件

- `data/gold/`：金标准
- `data/pred/`：当前用于验证评分器的手写模拟输出
- `data/eval_set/`：30 条主评测集（gold、reports、manifest）
- `aliases.json`：检验项目名称别名表
- `EVAL_PROTOCOL.md`：评测方案 v1.0（样本、指标、停止规则）
- `EVAL_PROTOCOL_CTX.md`：CTX 扩展评测方案 v1.0
- `prompts/extract_eval_set_ctx.txt`：30 条主评测集的 CTX 提示词
- `REPORT.md`：四类规则阶段评测报告（30 条主评测集结果、边界与局限）
- `run_eval.py`：评测器（默认四类；`--check-context` 加 CTX）
- `make_eval_set.py`：主评测集生成脚本
- `explore_step1.py` 至 `explore_step8.py`：构造评测器的教学探索脚本
- `tests/`：评分器自检

## 边界

这还不是完整的项目一 v1.0。四类规则在 30 条主评测集上的阶段报告已完成（`REPORT.md`）；CTX 已完成一次自动化复测且全对；`MAP`、第二模型对比与合并版报告仍待完成。
