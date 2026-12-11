# data/ 目录说明

- `gold/`：金标准（人工核对过的标准答案），文件名 = `记录号.json`
- `pred/`：待评测的 AI 输出，文件名 = `记录号.json`

## gold 格式

```json
{
  "record_id": "R001",
  "patient_id": "P001",
  "sex": "F",
  "age": 54,
  "specimen": "血清",
  "collected_at": "2026-11-03T07:20",
  "results": [
    {"item": "血红蛋白", "value": 98, "unit": "g/L", "ref_low": 130, "ref_high": 175}
  ]
}
```

## pred 格式

```json
{
  "record_id": "R001",
  "results": [
    {"item": "血红蛋白", "value": 89, "unit": "g/L"}
  ]
}
```

> 注意：**flag（↑/↓）不在任何文件里**——它由 value 与 ref_low/ref_high 现算。
