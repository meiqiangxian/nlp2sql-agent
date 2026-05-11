# Step 15 - LLM 优先接入（Qwen）与规划路由增强

## 本步设计目的

你明确要求“先把 LLM 用起来”，因此本步将策略调整为 LLM 优先：  
优先用 Qwen/OpenAI 兼容接口做 SQL 规划，失败时自动回退规则规划，保证可用性不受单点影响。

## 下一步设计目的

在 LLM 规划已稳定接入后，下一步再继续 IR 与不规则 CRUD 深化（复杂 JOIN/聚合/多条件），让模型规划更精准地映射到可执行 SQL。

## 本步目标

1. 支持 Qwen OpenAI 兼容接口（`/chat/completions`）
2. 默认规划模式改为 LLM 优先
3. 保留兼容：LLM 失败自动回退规则规划

## 本步实现内容

1. 升级 `llm_planner_service`：
   - 新增 OpenAI 兼容请求体构造（Qwen 可直接复用）
   - 兼容三种响应格式：
     - 直接 plan 对象
     - `{ "plan": {...} }`
     - `choices[0].message.content` 中 JSON（含 ```json 包裹场景）
2. 调整配置默认值：
   - `planner_mode` 默认改为 `llm`
3. 更新环境模板：
   - `.env.example` 默认 `PLANNER_MODE=llm`
   - 给出 Qwen 模型示例值（`qwen-plus`）
4. 按重定计划规则回写上一步文档：
   - Step 14 的“下一步”已改为 LLM 优先接入

## 文件清单与变更逻辑

### 新增文件

- `docs/development/step-15-llm-first-qwen-integration.md`：记录本步目标、改动和验证方式。

### 更新文件

- `app/services/llm_planner_service.py`：新增 Qwen/OpenAI 兼容请求与响应解析逻辑。
- `app/core/config.py`：默认规划模式改为 `llm`。
- `.env.example`：默认改为 LLM 优先并补充 Qwen 模型示例。
- `docs/development/step-14-write-pipeline-stabilization.md`：回写下一步计划。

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

### A. Qwen（OpenAI 兼容）配置

在 `.env` 中设置：

- `PLANNER_MODE=llm`
- `LLM_PLANNING_URL=<你的 Qwen 兼容地址>/chat/completions`
- `LLM_PLANNING_API_KEY=<你的 key>`
- `LLM_PLANNING_MODEL=qwen-plus`（或你实际使用模型）

### B. 浏览器 `/docs` 验证

1. 打开 `http://127.0.0.1:8000/docs`
2. 执行 `POST /v1/sessions`
3. 执行 `POST /v1/chat/messages`
4. 执行 `GET /v1/chat/stream`
5. 在 `tool_status(stage=nl2sql_plan)` 或 `result` 中确认：
   - `planner_source = llm`（模型可用时）
   - 若模型不可用，自动回退 `planner_source = rule`

## 预期关键输出

- Qwen 可用时：规划来源为 `llm`
- Qwen 异常时：不中断服务，自动回退 `rule`

## 结果说明

- 当前已实现 LLM（Qwen）优先规划并保证回退可用性。
- 下一步进入 Step 16：IR 中间表示与不规则 CRUD 复杂查询深化。
