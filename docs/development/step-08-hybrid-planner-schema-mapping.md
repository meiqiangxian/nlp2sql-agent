# Step 08 - 混合规划器（规则 + Schema 映射）

## 本步目标

去掉 Step 07 中对固定表/字段的硬编码，升级为“规则 + Schema 映射”的混合规划器，让 SQL 候选生成基于真实数据库结构动态决策。

## 本步实现内容

1. 新增 Schema 读取服务：
   - 动态读取业务库 `information_schema.columns`
   - 构建 `table -> columns` 快照
2. 升级 NL2SQL 规划器：
   - 基于规则识别意图（select/insert/update/delete）
   - 基于 Schema 选择目标表与候选字段
   - 引入术语到字段的基础映射（如“学号 -> student_no”）
   - 输出 `table_name`、`matched_columns`、`reasoning_summary`
3. 升级流式事件：
   - `tool_status(nl2sql_plan)` 增加命中表/字段和解释信息
   - `result` 事件增加 `table_name/matched_columns`
4. 与 SQL Guard 保持兼容：
   - 仍走 SQL Guard 风险评估与高风险确认事件

## 文件清单与变更逻辑

### 新增文件

- `app/services/schema_service.py`：新增业务库 schema 快照读取逻辑，提供动态库表字段上下文。
- `docs/development/step-08-hybrid-planner-schema-mapping.md`：记录本步方案、验证步骤与完整测试指令。

### 更新文件

- `app/services/nl2sql_planner.py`：从固定 `students/student_no` 模板升级为 Schema 感知规划器，输出目标表与命中字段。
- `app/services/chat_stream_service.py`：把规划解释信息透传到 SSE 事件，增强可解释性与可调试性。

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

## 完整测试指令（后端改动必备）

```bash
# 1) 依赖安装
pip install -r requirements.txt

# 2) 初始化控制库表
python -m app.scripts.init_db

# 3) 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 4) 健康检查
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/health/db

# 5) 创建会话（如已存在可换 session_id）
curl -X POST http://127.0.0.1:8000/v1/sessions \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s008\",\"user_id\":\"u001\",\"tenant_id\":\"t001\",\"status\":\"active\"}"

# 6) 提交 chat 消息（测试中文术语映射）
curl -X POST http://127.0.0.1:8000/v1/chat/messages \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s008\",\"user_id\":\"u001\",\"content\":\"查询学号20230001的学生信息\"}"

# 7) 订阅流（用上一步返回的 message_id/response_message_id 替换）
curl -N "http://127.0.0.1:8000/v1/chat/stream?session_id=s008&user_id=u001&message_id=<message_id>&response_message_id=<response_message_id>"
```

预期关键输出：

- `/health` 返回 `status=ok`
- `tool_status(nl2sql_plan)` 中出现 `table_name` 与 `matched_columns`
- `result` 事件中包含 `intent/sql_candidate/table_name/matched_columns`
- 写操作意图时仍触发 `risk_confirm`

## 人工检查项（示例）

1. 发送“查询学号...”与“删除学生...”两类消息，观察 `table_name/matched_columns` 是否变化。
2. 检查无 WHERE 的危险写入是否被 SQL Guard 拦截。
3. 确认 assistant 消息在流结束后正常落库。

## 结果说明

- 当前已从“固定字段模板”升级到“Schema 感知的混合规划器”。
- 下一步计划调整为 Step 09：Tool 优先重构（核心链路抽象为可复用工具，API 退化为薄封装），同时保留术语映射配置化与两阶段执行接口预留。
