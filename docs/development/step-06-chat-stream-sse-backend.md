# Step 06 - Chat 与 SSE 流式后端骨架

## 本步目标

实现新版大纲要求的流式后端最小闭环：支持提交 chat 消息，并通过 SSE 返回增量事件。

## 本步实现内容

1. 新增 chat 消息提交接口：
   - `POST /v1/chat/messages`
   - 校验 `session_id + user_id` 作用域
   - 写入 user 消息并返回 `response_message_id`
2. 新增流式输出接口：
   - `GET /v1/chat/stream`
   - 按 `session_id + user_id + message_id` 校验消息归属
   - 返回 `text/event-stream`
3. 新增 SSE 事件生成服务：
   - 事件类型：`tool_status`、`token`、`result`、`done`、`error`
   - 当前为演示回答（后续接入真实 NL2SQL）
4. 流结束后持久化 assistant 消息：
   - 使用 `response_message_id` 写入 `agent_messages`

## 文件清单与变更逻辑

### 新增文件

- `app/services/chat_stream_service.py`：新增 SSE 事件格式化与流式事件生成逻辑。
- `docs/development/step-06-chat-stream-sse-backend.md`：记录本步接口、校验方式与验收命令。

### 更新文件

- `app/schemas/control.py`：新增 `ChatMessageCreateRequest`，定义 chat 提交请求结构。
- `app/repositories/control_repo.py`：新增 `get_message_by_id`，用于流式接口按会话校验消息归属。
- `app/main.py`：新增 `/v1/chat/messages` 与 `/v1/chat/stream`，打通 chat+stream 链路。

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

1. 提交用户消息：

```bash
curl -X POST http://127.0.0.1:8000/v1/chat/messages \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s001\",\"user_id\":\"u001\",\"content\":\"帮我查一下学号20230001的学生信息\"}"
```

记录响应中的 `message_id` 与 `response_message_id`。

2. 订阅流式事件（将参数替换成上一步返回值）：

```bash
curl -N "http://127.0.0.1:8000/v1/chat/stream?session_id=s001&user_id=u001&message_id=<message_id>&response_message_id=<response_message_id>"
```

预期结果：

- 依次看到 `tool_status`、多次 `token`、`result`、`done` 事件
- 流结束后，`agent_messages` 表新增 assistant 消息记录

## 结果说明

- 当前已完成 ChatGPT 风格流式问答的后端骨架。
- 下一步将进入 Step 07：接入 NL2SQL 规划占位与 SQL Guard 风险校验骨架。
