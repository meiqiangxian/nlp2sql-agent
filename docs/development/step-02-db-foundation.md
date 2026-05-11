# Step 02 - 数据库连接层与控制库模型

## 本步目标

完成 MySQL 连接能力与控制库基础数据模型，为后续会话记忆、操作审计、回滚功能打基础。

## 本步实现内容

1. 增加数据库连接层：
   - `app/db/base.py`（ORM 基类）
   - `app/db/session.py`（Engine、Session 工厂、依赖注入）
2. 增加控制库 ORM 模型：
   - `agent_sessions`
   - `agent_messages`
   - `agent_operations`
   - `agent_operation_snapshots`
   - `agent_rollbacks`
   - `agent_memory_longterm`
3. 增加数据库初始化脚本：
   - `app/scripts/init_db.py`
4. 增加数据库连通性健康检查：
   - `GET /health/db`
5. 扩展配置项：
   - 新增 `MYSQL_ECHO`

## 文件清单与变更逻辑

### 新增文件

- `app/db/__init__.py`：初始化数据库层包结构。
- `app/db/base.py`：新增 ORM 基类，承载全量模型元数据。
- `app/db/session.py`：新增 MySQL 连接引擎和会话工厂，支持依赖注入式数据库访问。
- `app/models/__init__.py`：统一导出控制库模型，便于脚本和业务模块引用。
- `app/models/control.py`：新增会话、消息、操作、快照、回滚、长期记忆等核心控制表模型。
- `app/scripts/__init__.py`：初始化脚本包结构。
- `app/scripts/init_db.py`：新增数据库初始化逻辑，用于创建/校验控制表。

### 更新文件

- `app/main.py`：增加 `/health/db`，用于运行时数据库连通性检查。
- `app/core/config.py`：增加 `MYSQL_ECHO`，支持 SQL 调试日志开关。
- `.env.example`：补充 `MYSQL_ECHO` 示例配置，确保环境变量模板完整。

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
# 按你的 MySQL 信息修改 .env（host/user/password/database）
python -m app.scripts.init_db
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 人工检查项

1. 健康检查：
   - `GET http://127.0.0.1:8000/health`
2. 数据库检查：
   - `GET http://127.0.0.1:8000/health/db`
3. 表结构检查：
   - 在 MySQL 中确认 6 张控制表已创建

## 结果说明

- 当前已具备统一数据库连接与控制库模型能力。
- 下一步将进入 Step 03：会话/消息写入与最小 CRUD 工具接口封装。
