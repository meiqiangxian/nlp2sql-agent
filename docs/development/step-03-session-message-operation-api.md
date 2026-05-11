# Step 03 - 会话/消息/操作写入接口

## 本步目标

实现最小可用的控制层写入接口，先打通 `session`、`message`、`operation` 三类数据入库链路。

## 本步实现内容

1. 新增请求模型（Pydantic）：
   - `SessionCreateRequest`
   - `MessageCreateRequest`
   - `OperationCreateRequest`
2. 新增数据库仓储层（Repository）：
   - `create_session`
   - `create_message`
   - `create_operation`
   - 统一提交与冲突处理
3. 新增 API 接口：
   - `POST /v1/sessions`
   - `POST /v1/messages`
   - `POST /v1/operations`
4. 接口行为：
   - 写入成功返回 `status=ok`
   - 主键冲突等约束问题返回 `409`

## 文件清单与变更逻辑

### 新增文件

- `app/schemas/__init__.py`：初始化请求模型包结构。
- `app/schemas/control.py`：新增会话/消息/操作写入请求模型，提供字段约束与输入校验。
- `app/repositories/__init__.py`：初始化仓储层包结构。
- `app/repositories/control_repo.py`：新增控制表写入仓储逻辑，封装事务提交与冲突处理。
- `docs/development/step-03-session-message-operation-api.md`：记录本步开发目标、接口与验收方式。

### 更新文件

- `app/main.py`：新增三个写入接口，并将仓储层能力暴露为 API（含 409 冲突处理逻辑）。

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

1. 会话写入：

```bash
curl -X POST http://127.0.0.1:8000/v1/sessions \
  -H "Content-Type: application/json" \
  -d "{\"session_id\":\"s001\",\"user_id\":\"u001\",\"tenant_id\":\"t001\"}"
```

2. 消息写入：

```bash
curl -X POST http://127.0.0.1:8000/v1/messages \
  -H "Content-Type: application/json" \
  -d "{\"message_id\":\"m001\",\"session_id\":\"s001\",\"role\":\"user\",\"content\":\"查询今天新增订单\"}"
```

3. 操作日志写入：

```bash
curl -X POST http://127.0.0.1:8000/v1/operations \
  -H "Content-Type: application/json" \
  -d "{\"operation_id\":\"o001\",\"session_id\":\"s001\",\"user_id\":\"u001\",\"intent\":\"select\",\"sql_text\":\"SELECT 1\"}"
```

预期结果：3 个接口均返回 `status=ok`，且数据库对应表中有新增记录。

## 结果说明

- 当前已具备“会话/消息/操作”最小写入链路。
- 下一步将进入 Step 04：会话上下文读取与“上一步操作定位”能力。
