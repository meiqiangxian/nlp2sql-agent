# Step 12 - 业务库只读 SELECT 执行与结果回传

## 本步设计目的

把 Agent 的能力从“只输出 SQL 计划”推进到“可验证执行结果”：  
在安全边界内先打通只读查询执行，确保用户在对话中不仅看到计划，还能看到真实数据摘要，提升可用性与可解释性。

## 下一步设计目的

在只读查询已经稳定回传后，下一步将补齐“写操作执行前确认 + 执行后审计快照”闭环，让更新/删除场景也具备同等级别的可追溯与可回滚保障。

## 本步目标

1. 在 Tool 链中接入业务库只读查询执行器
2. 在 SSE 中返回查询阶段状态与结果摘要

## 本步实现内容

1. 新增只读查询工具：
   - 解析 SQL 形参并做最小参数推断（如 `student_no`）
   - 仅允许执行 `SELECT`
   - 返回 `row_count`、`rows`、`message`
2. 升级 `chat_tools`：
   - 在 `plan/guard/phase` 通过后，若意图为 `select` 则执行只读查询
   - 追加 `tool_status(stage=readonly_select)` 事件
   - 在 `result` 中增加 `query_preview` 与 `query_message`
3. 注释优化（中文）：
   - 会话隔离、确认门控、只读执行等关键逻辑均补充中文注释

## 文件清单与变更逻辑

### 新增文件

- `app/tools/query_tools.py`：封装只读查询执行与参数推断，限制仅执行 SELECT。
- `docs/development/step-12-readonly-select-execution.md`：记录本步设计目标、改动与验收步骤。

### 更新文件

- `app/tools/chat_tools.py`：接入只读执行工具，并把查询状态/结果透传到 SSE。

### 删除文件/逻辑

- 无

## 开发验证启动指令（Agent 本地检查）

```bash
python -m app.scripts.init_db
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 人工检查启动指令（你手动验收）

```bash
python -m app.scripts.init_db
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 完整测试指令（后端改动必备）

> 本步未新增依赖包，因此不需要安装命令。

1. 打开 `http://127.0.0.1:8000/docs`
2. 依次执行：
   - `GET /health`
   - `GET /health/db`
3. 执行 `POST /v1/sessions`，创建测试会话（如 `s012/u001`）
4. 执行 `POST /v1/chat/messages`，输入查询类问题（如“查询学号20230001的学生信息”）
5. 执行 `GET /v1/chat/stream`（`confirmed` 保持默认 `false`）并填入返回的 `message_id/response_message_id`
6. 观察 SSE 事件：
   - 出现 `tool_status` 且 `stage=readonly_select`
   - 最终 `result` 中包含 `query_preview` 与 `query_message`
7. 执行 `GET /v1/sessions/{session_id}/context`，确认 assistant 消息落库

## 预期关键输出

- `readonly_select` 阶段返回 `success=true`（查询成功场景）
- `result.query_preview` 返回最多 10 行样例数据
- `result.query_message` 显示查询执行结果说明

## 结果说明

- 当前已完成只读查询执行闭环：Agent 可在流式回复中回传真实查询摘要。
- 下一步将进入 Step 13：写操作执行门控增强（确认后执行）与操作快照审计联动。
