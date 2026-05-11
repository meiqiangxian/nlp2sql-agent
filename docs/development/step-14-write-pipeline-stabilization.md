# Step 14 - 写入链路稳定化与文档对齐

## 本步设计目的

将写操作确认执行链路与审计落库流程做一次稳定化收敛，确保 `stream -> 执行 -> operation/snapshot` 在同一编排路径下行为一致，为后续不规则 CRUD 的复杂语义执行打基础。

## 下一步设计目的

在写入链路稳定后，下一步聚焦“不规则 CRUD”核心能力：引入 IR（中间表示）与复杂 JOIN/聚合查询规划，使非模板化查询可稳定落地。

## 本步目标

1. 固化写操作执行工具链与调用参数约定
2. 确保编排层可输出写执行事件与结果摘要
3. 对齐开发文档节奏，保持步骤可追踪

## 本步实现内容

1. 收敛 `chat_tools` 编排签名与上下文透传：
   - 使用 `db/session_id/user_id` 明确会话边界
2. 保持写执行结果透传：
   - `tool_status(stage=write_execute)`
   - `result.write_execution`
3. 保持写入审计联动：
   - operation 记录
   - snapshot 记录（前后镜像）

## 文件清单与变更逻辑

### 新增文件

- `docs/development/step-14-write-pipeline-stabilization.md`：记录本步稳定化目的、验证方式与下一步方向。

### 更新文件

- 无（本步以链路稳定性校验与文档收敛为主，未新增代码改动）。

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
2. 执行 `POST /v1/sessions`，创建 `s014/u001`
3. 执行 `POST /v1/chat/messages`，输入写操作意图（如“删除学号20230003的学生”）
4. 执行 `GET /v1/chat/stream`（`confirmed=false`），确认出现 `risk_confirm`
5. 再执行同一请求（`confirmed=true`），确认：
   - 出现 `tool_status(stage=write_execute)`
   - `result.write_execution` 包含执行摘要
6. 执行 `GET /v1/sessions/{session_id}/context`，确认 assistant 消息入库
7. 在控制库核对 `agent_operations` / `agent_operation_snapshots` 是否有联动记录

## 结果说明

- 当前写入链路的编排、执行与审计落库保持一致，可稳定支撑后续增强。
- 下一步进入 Step 15：LLM 优先接入（Qwen）与规划路由增强，先把模型规划跑通，再继续 IR 与不规则 CRUD 深化。
