# Step 08 → Step 10：information_schema 查询行键名修复

## 背景区间

- **Step 08**：引入 `load_schema_snapshot()`，从 `information_schema` 读取列元数据。
- **Step 10**：联调 `/v1/chat/stream` 时，在 `nl2sql_plan` 阶段触发运行时错误。

## 现象（Symptom）

SSE 流中出现：

```text
event: error
data: {"message": "Could not locate column in row for column 'table_name'"}
```

发生在 `intent_parse` 之后，说明规划链路在读 Schema 时失败。

## 根因（Root cause）

部分 MySQL + PyMySQL + SQLAlchemy 组合下，`information_schema` 结果行的**列名**与代码中使用的 `row["table_name"]` / `row["column_name"]` 不一致（例如仅暴露 `TABLE_NAME` 等），导致 `RowMapping` 访问失败。

## 修复内容

文件：`app/services/schema_service.py`

1. SQL 改为显式别名：`c.TABLE_NAME AS table_name`、`c.COLUMN_NAME AS column_name`，并统一使用 `information_schema.COLUMNS` 与 `TABLE_SCHEMA`。
2. 读取行时增加键名回退：`table_name` / `TABLE_NAME` / 小写匹配 `table_name`，列名同理。
3. 若仍无法解析表名或列名则跳过该行，避免脏数据打断快照构建。

## 如何复验

1. 启动服务后打开 `/docs`。
2. 按 Step 10 文档：`POST /v1/sessions` → `POST /v1/chat/messages` → `GET /v1/chat/stream`。
3. 预期：`tool_status` 中 `nl2sql_plan` 正常出现，不再出现上述 `table_name` 相关 error。

## 相关 Step 文档

- `docs/development/step-08-hybrid-planner-schema-mapping.md`
- `docs/development/step-10-term-mapping-and-two-phase-state.md`
