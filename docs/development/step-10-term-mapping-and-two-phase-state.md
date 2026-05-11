# Step 10 - 术语映射配置化与两阶段执行状态机

## 本步设计目的

把“业务术语理解”与“高风险执行控制”从硬编码逻辑中解耦：  
一方面将术语映射外置为可配置文件，降低改词改代码成本；另一方面将执行流程显式建模为 `plan/confirm/execute`，保证 Agent 在高风险写操作下可控、可解释。

## 本步目标

1. 术语映射配置化（字典外置）
2. 两阶段执行状态机落地（plan/confirm/execute）

## 本步实现内容

1. 新增术语映射配置文件：
   - `app/config/term_mapping.json`
2. 新增术语映射加载服务：
   - `load_term_mapping()`（带缓存）
   - 规划器优先使用外置映射，空配置时回退默认映射
3. 新增执行状态机工具：
   - `resolve_execution_phase()` 返回 `blocked/confirm_required/execute`
4. 升级 chat Tool 编排：
   - 风险写操作在未确认时进入 `confirm_required`
   - 流里返回 `risk_confirm` 并结束当前回合
   - 通过 `confirmed=true` 再次请求可进入执行阶段
5. 升级 stream 接口参数：
   - `GET /v1/chat/stream` 增加 `confirmed`（默认 `false`）

## 文件清单与变更逻辑

### 新增文件

- `app/config/term_mapping.json`：外置业务术语到字段的映射配置。
- `app/services/term_mapping_service.py`：加载并缓存术语映射，供规划器使用。
- `app/tools/execution_state_machine.py`：两阶段执行状态判断工具，统一执行门控策略。
- `docs/development/step-10-term-mapping-and-two-phase-state.md`：记录本步设计、测试与验收标准。

### 更新文件

- `app/services/nl2sql_planner.py`：接入外置术语映射，移除固定词典依赖，保留默认回退。
- `app/tools/chat_tools.py`：接入状态机并按阶段输出 SSE 事件（含确认等待逻辑）。
- `app/main.py`：`/v1/chat/stream` 增加 `confirmed` 参数并透传到 Tool 层。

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

1. 打开 `http://127.0.0.1:8000/docs`
2. 依次执行：
   - `GET /health`
   - `GET /health/db`
3. 执行 `POST /v1/sessions`，创建测试会话（例如 `s010/u001`）
4. 执行 `POST /v1/chat/messages`，输入高风险意图（例如“删除学号20230001的学生”）
5. 执行 `GET /v1/chat/stream`（`confirmed=false`）：
   - 填入 `session_id/user_id/message_id/response_message_id`
   - 预期看到 `risk_confirm`，并在 `result` 中看到 `phase=confirm_required`
6. 使用同一条消息，再次执行 `GET /v1/chat/stream`（`confirmed=true`）：
   - 预期进入执行阶段，看到 `result` 中 `phase=execute`
7. 执行 `GET /v1/sessions/{session_id}/context`，确认 assistant 消息落库

预期关键输出：

- `tool_status` 出现 `stage=execution_phase`
- 高风险写请求在未确认时不进入执行
- `confirmed=true` 后可继续执行链路并结束回合

## 人工检查项（示例）

1. 修改 `app/config/term_mapping.json` 中某个术语映射后重试，观察 `nl2sql_plan` 的 `matched_columns` 是否变化。
2. 对比 `confirmed=false` 与 `confirmed=true` 的 SSE 返回差异，确认阶段门控生效。

## 下一步设计目的

在已有“术语可配置 + 两阶段执行门控”基础上，下一步将引入可插拔 LLM few-shot 规划接口与策略路由，让规划器在规则/映射不足时可自动升级到模型推理，同时保持 SQL Guard 的安全兜底。

## 结果说明

- 当前已完成术语映射配置化和两阶段执行状态机，Agent 在高风险写入场景具备“先确认再执行”的控制能力。
- Step 11（LLM 规划预留与策略路由）见 `docs/development/step-11-llm-planner-stub-and-policy-routing.md`。
