# mysql-nl-agent

自然语言转 MySQL CRUD 智能代理 —— 用中文对话操作你的数据库。

## 能力概览

- **NL → SQL**：混合规划器（LLM + 规则），将中文自然语言转为可执行 SQL
- **SQL Guard**：自动拦截全表 UPDATE/DELETE 等危险操作，高风险的需二次确认
- **两阶段写入**：规划 → 确认 → 执行，每步可审计可追溯
- **审计快照**：每次写操作自动记录前后数据快照
- **操作回滚**：支持补偿 SQL 回滚误操作
- **SSE 流式对话**：ChatGPT 风格的流式聊天前端
- **会话隔离**：按用户 + 会话隔离上下文和记忆

## 技术栈

| 层 | 技术 |
|---|---|
| 框架 | Python + FastAPI |
| ORM | SQLAlchemy 2.x |
| 数据库 | MySQL 8.0 |
| LLM | OpenAI 兼容 API（Qwen / 通义千问） |
| 流式 | Server-Sent Events (SSE) |
| 前端 | 原生 HTML + CSS + JavaScript |

## 快速开始

### 1. 环境准备

- Python 3.11+
- MySQL 8.0+

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 初始化数据库

```bash
# 创建业务库和代理控制库
mysql -u root -p < sql/edu_system_init.sql
mysql -u root -p < sql/agent_control_init.sql

# 或使用脚本
python -m app.scripts.init_db
```

### 4. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入数据库连接信息和 LLM 配置：

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password

# LLM 规划器（可选，不配则使用规则规划器）
PLANNER_MODE=llm
LLM_PLANNING_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_PLANNING_API_KEY=your_api_key
LLM_PLANNING_MODEL=qwen-plus
```

### 5. 启动服务

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

浏览器打开 `http://localhost:8000` 即可使用聊天界面。

## 项目结构

```
app/
├── main.py              # FastAPI 入口，全部 API 路由
├── core/config.py       # 配置管理（pydantic-settings）
├── db/                  # 数据库引擎与会话工厂
├── models/              # SQLAlchemy ORM 模型
├── schemas/             # Pydantic 请求/响应模型
├── repositories/         # 数据访问层
├── services/            # 业务服务
│   ├── nl2sql_planner.py       # 规则规划器
│   ├── llm_planner_service.py  # LLM 规划器
│   ├── sql_guard_service.py    # SQL 安全守卫
│   ├── schema_service.py       # 实时读取库表结构
│   ├── rollback_service.py     # 回滚服务
│   └── term_mapping_service.py # 中文术语映射
├── tools/               # 工具编排
│   ├── chat_tools.py             # 对话主流程
│   ├── planning_tools.py         # 统一规划入口
│   ├── planning_policy.py        # 规划模式路由
│   ├── execution_state_machine.py # 两阶段确认状态机
│   ├── query_tools.py            # SELECT 执行器
│   ├── write_tools.py            # INSERT/UPDATE/DELETE 执行器
│   └── plan_rewrites.py          # 计划后处理改写
└── config/               # 术语映射表、少样本示例
frontend/                 # Web 聊天界面
sql/                      # 数据库初始化脚本
docs/                     # 设计文档与开发记录
```

## API 概览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/v1/sessions` | 创建会话 |
| GET | `/v1/sessions` | 会话列表 |
| GET | `/v1/sessions/{id}/context` | 会话上下文 |
| POST | `/v1/chat/messages` | 发送消息 |
| GET | `/v1/chat/stream` | SSE 流式响应 |
| POST | `/v1/operations/{id}/confirm` | 确认高风险操作 |
| POST | `/v1/operations/{id}/rollback` | 回滚操作 |

## 教务数据库（edu_system）

系统内置教务管理场景的演示数据，包含 12 张表：

学期、院系、专业、班级、教师、学生、课程、开课、选课、成绩、教室、课表

示例自然语言查询：

- "查询计算机学院的所有学生"
- "张三的高等数学成绩是多少"
- "新增一条选课记录，学生李四选修 Python 程序设计"
- "把张三的高等数学成绩改成 95 分"

## 开发进度

项目采用 15 步渐进式开发，每个步骤有详细记录文档见 `docs/development/`。

## License

MIT
