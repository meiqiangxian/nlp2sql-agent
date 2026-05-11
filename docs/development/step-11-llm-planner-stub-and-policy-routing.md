# Step 11 - LLM 规划接口预留与策略路由

## 本步设计目的

在保留 **SQL Guard 统一兜底** 的前提下，把「谁来生成 SQL 草案」做成可插拔：默认仍走规则 + Schema；当配置外部规划服务时，可走 **HTTP JSON 规划**，失败或无配置时自动回退规则，避免线上因模型不可用而中断。

## 下一步设计目的

在规划结果可信且已确认的前提下，下一步把 **SELECT 只读执行** 接到 Tool 链与 SSE（真实查 `edu_system` 并回传行集摘要），形成「规划 → 风控 →（确认）→ 执行只读」的闭环。

## 本步目标

1. 策略路由：`rule` / `llm` / `auto`
2. LLM 规划 HTTP 预留（stdlib，无新增依赖）
3. Few-shot 示例外置 JSON（可为空数组）
4. Schema 摘要供规划请求体使用
5. SSE `nl2sql_plan` / `result` 中增加 `planner_source`（`rule` 或 `llm`）

## 本步实现内容

1. 配置项（`app/core/config.py`、`.env.example`）：
   - `planner_mode`、`llm_planning_url`、`llm_planning_api_key`、`llm_planning_model`、`llm_planning_timeout_seconds`
2. `app/services/schema_service.py`：新增 `build_schema_digest()`，生成有边界的 schema 文本供规划请求使用。
3. `app/services/llm_planner_service.py`：若配置了 URL，则 `POST` JSON；解析成功则得到 `SqlPlan`，否则返回 `None`。
4. `app/tools/planning_policy.py`：按模式选择规则规划或 LLM 规划（失败回退规则）。
5. `app/tools/planning_tools.py`：`PlanningToolResult` 增加 `planner_source`。
6. `app/tools/chat_tools.py`：SSE 中透出 `planner_source`。
7. `app/config/llm_few_shot_examples.json`：few-shot 列表示例占位（默认 `[]`）。

## 文件清单与变更逻辑

### 新增文件

- `app/config/llm_few_shot_examples.json`：外置 few-shot 示例列表（供规划请求体 `few_shot` 字段使用）。
- `app/services/llm_planner_service.py`：可选 HTTP 规划客户端与响应解析。
- `app/tools/planning_policy.py`：规划策略路由（rule / llm / auto）。
- `docs/development/step-11-llm-planner-stub-and-policy-routing.md`：本步说明与验收方式。

### 更新文件

- `app/core/config.py`：新增规划与 LLM 相关环境变量字段。
- `.env.example`：补充上述变量的示例与注释。
- `app/services/schema_service.py`：新增 `build_schema_digest()`。
- `app/tools/planning_tools.py`：接入策略路由并返回 `planner_source`。
- `app/tools/chat_tools.py`：SSE 载荷增加 `planner_source`；修复确认分支 `result` 缩进问题。
- `docs/development/step-10-term-mapping-and-two-phase-state.md`：结果说明中指向本步文档。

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

## 完整测试指令（本步未新增 pip 包，默认用浏览器 `/docs`）

### A. 默认规则规划（`PLANNER_MODE=auto` 且未配置 URL）

1. 打开 `http://127.0.0.1:8000/docs`
2. `GET /health`、`GET /health/db`
3. `POST /v1/sessions`（先建会话，再 chat）
4. `POST /v1/chat/messages` → `GET /v1/chat/stream`（`confirmed` 按需）
5. 在 SSE 的 `tool_status` 且 `stage=nl2sql_plan` 中确认 **`planner_source` 为 `rule`**

### B. 外置 LLM 规划（需自建兼容 HTTP 服务）

1. 在 `.env` 中设置：`PLANNER_MODE=auto` 或 `llm`，并填写 `LLM_PLANNING_URL`（及可选 `LLM_PLANNING_API_KEY`）
2. 规划服务应接受 JSON 请求体，字段包括：`user_query`、`schema_digest`、`few_shot`、`model`
3. 响应体为 **单对象** 或与下列字段等价的 `plan` 包装：

```json
{
  "intent": "select",
  "sql_candidate": "SELECT * FROM students WHERE student_no = :student_no LIMIT 5",
  "risk_level": "low",
  "reasoning_summary": "示例",
  "table_name": "students",
  "matched_columns": ["student_no"]
}
```

4. 再次走 `/docs` 中 chat + stream，确认 `planner_source` 为 **`llm`**（若 HTTP 失败则仍为 `rule`）

### C. Few-shot 文件

- 编辑 `app/config/llm_few_shot_examples.json`：非空数组时，其内容会进入请求体 `few_shot` 字段（具体结构由你的规划服务约定）。

## 人工检查项（示例）

1. 未配置 `LLM_PLANNING_URL` 时，`planner_source` 恒为 `rule`。
2. 配置错误 URL 或返回非 JSON 时，应静默回退 `rule`，服务不崩溃。
3. `schema_digest` 在请求体中应非空（业务库有表时）。

## 结果说明

- 已完成规划策略路由与 LLM HTTP 预留；SQL Guard 仍在 `planning_tools` 内统一执行。
- 下一步 Step 12：业务库 **SELECT 只读执行器** 与结果经 SSE 回传。
