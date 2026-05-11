# Step 15 → Step 16：去除「演示模式」文案与查询 bind 补全

## 背景区间

- Step 15：已接入 Qwen/LLM 优先规划
- 前端仍复用 `build_demo_answer` 的固定提示语，易与真实链路混淆

## 现象（Symptom）

- 用户在前端看到「当前为流式演示模式…」
- 部分 `SELECT` 因占位符如 `:schedule_id` 未填导致 SQL 绑定失败

## 根因（Root cause）

- `app/services/chat_stream_service.py` 的 `build_demo_answer` 仍含演示文案
- `app/tools/query_tools.py` 的 `build_query_params` 未覆盖 `*_id` 形参

## 修复内容

- 更新 `build_demo_answer`：改为中性说明，不再出现“演示模式”
- 扩展 `build_query_params`：对 `*_id` 形参用话内数字做兜底避免缺 bind

## 如何复验

- 同一会话发任意问题，流式 `token` 不应再出现「流式演示模式」
- 对含 `:schedule_id` 等占位 SQL，用户话里无数字时可能仍可能失败（属业务语义/规划问题，下步在 IR/闲聊分流里处理）

## 相关文件

- `app/services/chat_stream_service.py`
- `app/tools/query_tools.py`

---

## 补记：按姓名查分（中文姓名、成绩语义）

- **问题**：`student_no` 从话里只抽数字，用户说「学生张三的分数」时无 bind；单表 `students` 也拿不到分数字段（成绩在 `grades` 经 `enrollments` 链）。
- **处理**（实现见 `app/tools/plan_rewrites.py`、`app/tools/planning_tools.py`、`app/tools/query_tools.py`）：
  - 问句含「分数/成绩/绩点/…」且原 select 仍落在 `students` 时，重写成多表只读 `SELECT`（占位符 `:q` 支持姓名或学号）。
  - `extract_query_identifier` 在「学生…的…」子串上解析姓名，避免把「的」等吃到姓名里；姓名仍可用于 `student_no` 的库内回查。
