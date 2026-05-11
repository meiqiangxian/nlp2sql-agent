# Step 05 - 回滚执行接口骨架

## 本步目标

实现“回滚执行”最小闭环：支持按操作定位回滚目标、记录回滚日志、流转原操作状态，并提供可选的补偿 SQL 执行能力。

## 本步实现内容

1. 新增回滚请求模型：
   - 支持 `session_id`、`user_id` 作用域校验
   - 支持 `rollback_sql` 与参数
   - 支持 `execute_sql` 开关（默认仅记录，不执行）
2. 新增回滚服务层：
   - 封装在业务库执行补偿 SQL 的能力（事务内执行）
3. 扩展仓储层：
   - 按作用域查询操作
   - 写入回滚记录
   - 将原操作标记为 `rolled_back`
4. 新增接口：
   - `POST /v1/operations/{operation_id}/rollback`
5. 状态流转：
   - 默认：`recorded`（只登记补偿 SQL）
   - 执行成功：`executed`
   - 执行失败：`failed`

## 文件清单与变更逻辑

### 新增文件

- `app/services/__init__.py`：初始化服务层包结构。
- `app/services/rollback_service.py`：新增补偿 SQL 执行逻辑，面向业务库事务执行。
- `docs/development/step-05-rollback-execution-skeleton.md`：记录本步能力、验证方式与接口示例。

### 更新文件

- `app/schemas/control.py`：新增 `RollbackExecuteRequest`，定义回滚接口输入约束。
- `app/repositories/control_repo.py`：新增按作用域查询操作、回滚记录写入、原操作状态更新逻辑。
- `app/main.py`：新增回滚执行接口，串联校验、可选补偿执行、回滚记录与状态流转。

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

1. 先写入一个可回滚操作（示例）：

```bash
curl -X POST http://127.0.0.1:8000/v1/operations \
  -H "Content-Type: application/json" \
  -d "{\"operation_id\":\"o_rollback_001\",\"session_id\":\"s001\",\"user_id\":\"u001\",\"intent\":\"update\",\"sql_text\":\"UPDATE students SET status='在读' WHERE student_no='20230001'\"}"
```

2. 仅记录回滚（不执行 SQL）：

```bash
curl -X POST http://127.0.0.1:8000/v1/operations/o_rollback_001/rollback \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s001\",\"user_id\":\"u001\",\"rollback_sql\":\"UPDATE students SET status='毕业' WHERE student_no='20230001'\",\"execute_sql\":false}"
```

3. 执行补偿 SQL（在业务库执行）：

```bash
curl -X POST http://127.0.0.1:8000/v1/operations/o_rollback_001/rollback \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s001\",\"user_id\":\"u001\",\"rollback_sql\":\"UPDATE students SET status='在读' WHERE student_no='20230001'\",\"execute_sql\":true}"
```

预期结果：

- 接口返回 `status=ok`
- `rollback_status` 为 `recorded` 或 `executed`
- 原 `agent_operations.status` 被更新为 `rolled_back`
- `agent_rollbacks` 有对应记录；若执行失败则状态为 `failed`

## 结果说明

- 当前已具备“回滚执行骨架”。
- 下一步将进入 Step 06：自然语言入口（意图识别 + SQL 计划结构）并接入安全校验骨架。
