# Step 07 - NL2SQL 规划与 SQL Guard 骨架

## 本步目标

将流式问答从“纯演示文本”升级为“可解释的执行计划流”，在流中输出 NL2SQL 规划结果和 SQL 风险校验结果。

## 本步实现内容

1. 新增 NL2SQL 规划器骨架：
   - 根据用户输入做最小意图识别（select/insert/update/delete）
   - 输出 `sql_candidate`、`risk_level`、`reasoning_summary`
2. 新增 SQL Guard 骨架：
   - 拦截无 WHERE 的 update/delete
   - 对写操作返回高风险与二次确认建议
3. 扩展 SSE 事件流：
   - 新增 `tool_status` 的 nl2sql 与 sql_guard 阶段输出
   - 新增 `risk_confirm` 事件（高风险写操作）
   - `result` 事件增加 `intent/sql_candidate/risk_level`
4. 保持最小闭环兼容：
   - 仍返回 token 流
   - 仍在流结束后落库 assistant 消息

## 文件清单与变更逻辑

### 新增文件

- `app/services/nl2sql_planner.py`：新增 NL2SQL 规划骨架，输出结构化 SQL 计划。
- `app/services/sql_guard_service.py`：新增 SQL 风险校验骨架，提供拦截与确认建议。
- `docs/development/step-07-nl2sql-plan-and-sql-guard-skeleton.md`：记录本步能力、事件协议与验收步骤。

### 更新文件

- `app/services/chat_stream_service.py`：把 SSE 流从演示文本升级为“规划 -> 校验 -> 风险事件 -> token/result”流程。

### 删除文件/逻辑

- 无

## 开发验证启动指令（Agent 本地检查）

```bash
pip install -r requirements.txt
python -m app.scripts.init_db
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 人工检查启动指令（你手动验收）

```bash
pip install -r requirements.txt
cp .env.example .env
# 修改 .env 中 MySQL 连接信息（业务库 + 控制库）
python -m app.scripts.init_db
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 人工检查项（示例）

1. 先提交 chat 消息（建议测试删除意图）：

```bash
curl -X POST http://127.0.0.1:8000/v1/chat/messages \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s001\",\"user_id\":\"u001\",\"content\":\"删除学号20230001的学生\"}"
```

2. 订阅流式输出：

```bash
curl -N "http://127.0.0.1:8000/v1/chat/stream?session_id=s001&user_id=u001&message_id=<message_id>&response_message_id=<response_message_id>"
```

预期结果：

- 能看到 `tool_status`（nl2sql_plan、sql_guard）
- 写操作时会出现 `risk_confirm`
- 最终有 `result` 和 `done`
- `result` 中包含 `intent/sql_candidate/risk_level`

## 结果说明

- 当前已具备“自然语言 -> SQL 计划 -> 风险评估”的流式可解释链路骨架。
- 下一步计划重定为“先去硬编码、再增强泛化”，分两步推进：
  - Step 08：实现“规则 + Schema 映射”混合规划器（动态读取库表字段，消除固定 `students/student_no` 硬编码）。
  - Step 09：引入术语映射层与两阶段执行流（先输出计划与风险，高风险确认后执行），并为接入 LLM few-shot 预留接口。
