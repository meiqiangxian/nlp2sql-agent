# Step 01 - 项目骨架与基础配置

## 本步目标

建立可运行的后端基础骨架，为后续实现 NL2SQL、记忆与回滚能力提供统一入口。

## 本步实现内容

1. 新增依赖清单：`requirements.txt`
2. 建立应用入口：`app/main.py`（FastAPI + `/health`）
3. 建立配置模块：`app/core/config.py`（基于 `pydantic-settings`）
4. 新增环境变量模板：`.env.example`
5. 初始化包结构：`app/__init__.py`

## 文件清单与变更逻辑

### 新增文件

- `requirements.txt`：新增项目基础依赖，保证 FastAPI、配置管理和 MySQL ORM 能正常运行。
- `app/__init__.py`：初始化应用包，便于统一模块导入。
- `app/main.py`：新增服务入口与 `/health` 健康检查逻辑。
- `app/core/config.py`：新增集中配置读取逻辑，统一从 `.env` 加载运行参数。
- `.env.example`：新增环境变量模板，降低本地启动配置成本。

### 更新文件

- 无

### 删除文件/逻辑

- 无

## 运行方式

1. 安装依赖：

```bash
pip install -r requirements.txt
```

2. 复制环境变量模板并按需修改：

```bash
cp .env.example .env
```

3. 启动服务：

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. 健康检查：

```bash
GET /health
```

预期返回：`status=ok`，并包含 app 与 env 信息。

## 结果说明

- 当前已具备统一 API 入口和配置注入能力。
- 下一步将实现数据库连接层与控制库基础数据模型（`agent_sessions` 等）。
