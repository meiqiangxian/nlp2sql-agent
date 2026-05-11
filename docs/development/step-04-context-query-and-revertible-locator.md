# Step 04 - 会话上下文读取与可撤销操作定位

## 本步目标

补齐会话读取能力，支持按 `user_id + session_id` 查询上下文，并提供“最近一次可撤销操作”定位接口。

## 本步实现内容

1. 在仓储层新增会话上下文查询能力：
   - 查询会话主体信息
   - 查询最近消息列表
   - 查询最近操作列表
2. 在仓储层新增“最近可撤销操作”定位能力：
   - 限定为 `insert/update/delete`
   - 限定 `status=success`
   - 按时间倒序取最近一条
3. 新增 API 接口：
   - `GET /v1/sessions/{session_id}/context?user_id=...&limit=...`
   - `GET /v1/sessions/{session_id}/latest-revertible-operation?user_id=...`
4. 行为约束：
   - 会话必须匹配当前 `user_id`，否则返回 404
   - 无可撤销操作时返回 `operation=null`

## 文件清单与变更逻辑

### 新增文件

- `docs/development/step-04-context-query-and-revertible-locator.md`：记录本步开发内容、接口说明与验收方式。

### 更新文件

- `app/repositories/control_repo.py`：新增 `get_session_context` 与 `get_latest_revertible_operation`，实现上下文检索与可撤销操作定位逻辑。
- `app/main.py`：新增两个读取接口并做结果序列化，向外暴露上下文与回滚候选查询能力。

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
# 修改 .env 中 MySQL 连接信息
python -m app.scripts.init_db
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 人工检查项（示例）

1. 查询会话上下文：

```bash
curl "http://127.0.0.1:8000/v1/sessions/s001/context?user_id=u001&limit=10"
```

预期结果：返回 `session`、`messages`、`operations` 三段数据。

2. 查询最近可撤销操作：

```bash
curl "http://127.0.0.1:8000/v1/sessions/s001/latest-revertible-operation?user_id=u001"
```

预期结果：若存在最近一次成功的 `insert/update/delete`，返回该 `operation`；否则返回 `operation=null`。

## 结果说明

- 当前已具备回滚前置能力：可定位“上一步可撤销操作”。
- 下一步将进入 Step 05：回滚执行接口（事务内回滚标记 + 事务外补偿记录骨架）。
