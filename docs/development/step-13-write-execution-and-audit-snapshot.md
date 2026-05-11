# Step 13 - 写操作确认执行与快照审计联动

## 本步设计目的

把写操作从“只停留在确认阶段”升级为“确认后可执行并可审计”：  
当用户明确确认后，系统执行 `INSERT/UPDATE/DELETE`，并把执行记录与前后快照写入控制库，形成后续回滚与追踪基础。

## 下一步设计目的

在写操作已能执行和留痕后，下一步将增强“回滚自动化”：基于快照生成补偿 SQL，并提供一键撤销最近写操作的编排入口。

## 本步目标

1. 写操作在 `confirmed=true` 时可执行
2. 执行后写入 `agent_operations` 与 `agent_operation_snapshots`
3. SSE 返回写入执行结果摘要

## 本步实现内容

1. 新增写操作工具 `app/tools/write_tools.py`：
   - `build_write_params()`：根据用户输入和 SQL 占位符做最小参数推断
   - `execute_write_with_snapshot()`：执行写入并收集前后快照
   - 仅支持 `INSERT/UPDATE/DELETE`
   - 快照值做 JSON 兼容归一化（日期时间转字符串）
2. 扩展控制库仓储：
   - 新增 `create_operation_snapshot()`，写入 `agent_operation_snapshots`
3. 升级 `chat_tools` 编排：
   - `stream_chat_turn_tool()` 接收 `db/session_id/user_id`
   - 写操作在确认后执行并记录 operation + snapshot
   - 增加 `tool_status(stage=write_execute)` 事件
   - `result` 增加 `write_execution` 摘要
4. 更新接口调用：
   - `main.py` 的 stream 调用按新签名透传会话上下文

## 文件清单与变更逻辑

### 新增文件

- `app/tools/write_tools.py`：写操作执行与快照采集工具。
- `docs/development/step-13-write-execution-and-audit-snapshot.md`：记录本步目标、实现与测试步骤。

### 更新文件

- `app/repositories/control_repo.py`：新增 `create_operation_snapshot()`。
- `app/tools/chat_tools.py`：接入写操作执行与审计落库，并输出写入执行事件。
- `app/main.py`：更新 stream 编排调用参数。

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
2. 执行 `POST /v1/sessions` 创建测试会话（如 `s013/u001`）
3. 执行 `POST /v1/chat/messages`，输入写操作意图（如“删除学号20230003的学生”）
4. 第一次执行 `GET /v1/chat/stream`（`confirmed=false`）：
   - 预期出现 `risk_confirm`
   - `result.phase=confirm_required`
5. 第二次执行同一条 `GET /v1/chat/stream`（`confirmed=true`）：
   - 预期出现 `tool_status(stage=write_execute)`
   - `result.write_execution` 含 `success/affected_rows`
6. 执行 `GET /v1/sessions/{session_id}/context`，确认 assistant 消息落库
7. 在控制库检查：
   - `agent_operations` 有新记录
   - `agent_operation_snapshots` 有对应快照记录

## 预期关键输出

- 未确认时不会执行写操作
- 确认后会执行写操作并回传 `write_execution`
- 控制库可看到 operation 与 snapshot 联动记录

## 结果说明

- 当前已完成写操作确认执行与审计联动，写入路径具备可追踪基础。
- 下一步将进入 Step 14：基于快照的自动补偿回滚编排。
