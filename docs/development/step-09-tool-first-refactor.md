# Step 09 - Tool 优先重构（API 薄封装）

## 本步目标

将 chat 关键链路从“接口直接编排”重构为“Tool 优先编排”，让后续 Agent/CLI/HTTP 共享同一套核心能力。

## 本步实现内容

1. 新增 Tool 层目录与能力拆分：
   - `planning_tools`：统一封装 SQL 规划与风险校验链路
   - `chat_tools`：统一封装消息创建、消息读取、流式编排、assistant 落库
2. API 退化为薄封装：
   - `POST /v1/chat/messages` 改为调用 `create_chat_message_tool`
   - `GET /v1/chat/stream` 改为调用 `load_user_message_tool + stream_chat_turn_tool`
3. 保持向后兼容：
   - 接口路径与请求结构不变
   - SSE 事件协议不变（tool_status/token/risk_confirm/result/done/error）
4. 注释增强：
   - 对关键逻辑补充“为什么这样做”的注释（会话隔离、工具复用、状态持久化）

## 文件清单与变更逻辑

### 新增文件

- `app/tools/__init__.py`：初始化 Tool 层包结构。
- `app/tools/planning_tools.py`：封装规划+风控工具链，供编排层统一调用。
- `app/tools/chat_tools.py`：封装 chat 领域工具（创建消息、加载消息、流式回合、落库）。
- `docs/development/step-09-tool-first-refactor.md`：记录本步重构内容与完整测试流程。

### 更新文件

- `app/main.py`：接口层改为 Tool 调用，降低业务耦合并保留 HTTP 协议适配。
- `app/services/schema_service.py`：补充关键注释，说明动态 schema 的设计目的。
- `app/services/nl2sql_planner.py`：补充关键注释，说明评分与主键选择策略。
- `docs/development/step-08-hybrid-planner-schema-mapping.md`：回写“下一步计划”为 Tool 优先重构（按重定计划规则）。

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
# 1) 安装依赖
pip install -r requirements.txt

# 2) 初始化控制库
python -m app.scripts.init_db

# 3) 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 4) 健康检查
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/health/db

# 5) 创建会话
curl -X POST http://127.0.0.1:8000/v1/sessions \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s009\",\"user_id\":\"u001\",\"tenant_id\":\"t001\",\"status\":\"active\"}"

# 6) 提交 chat 请求
curl -X POST http://127.0.0.1:8000/v1/chat/messages \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s009\",\"user_id\":\"u001\",\"content\":\"查询学号20230001的学生信息\"}"

# 7) 流式订阅（替换返回值）
curl -N "http://127.0.0.1:8000/v1/chat/stream?session_id=s009&user_id=u001&message_id=<message_id>&response_message_id=<response_message_id>"

# 8) 查看上下文确认 assistant 消息已落库
curl "http://127.0.0.1:8000/v1/sessions/s009/context?user_id=u001&limit=20"
```

预期关键输出：

- 健康接口返回 `status=ok`
- SSE 按顺序输出 `tool_status -> token -> result -> done`
- `context` 返回里包含本轮 user/assistant 消息
- 行为与重构前一致，但主链路逻辑已沉淀到 Tool 层

## 结果说明

- 当前已完成 Tool 优先重构，接口层成为协议适配器，核心能力可直接复用于 Agent 编排。
- 下一步将进入 Step 10：术语映射配置化（字典外置）与两阶段执行状态机（plan/confirm/execute）落地。
