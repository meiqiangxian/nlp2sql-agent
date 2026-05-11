# 基于自然语言的 MySQL CRUD 智能体方案（含上下文记忆、回滚与流式前端）

## 1. 背景与目标

构建一个可生产落地的智能体系统，使用户仅通过自然语言完成对 MySQL 的 CRUD 操作，并满足以下关键能力：

- 自然语言到数据库操作的可靠转换（可解释、可审计、可控）
- 具备上下文记忆，支持多轮对话
- 记忆按“用户 + 对话框（会话）”隔离
- 支持“用户发现上一步误操作后触发回滚”
- 保障数据安全（权限控制、注入防护、危险操作约束）
- 提供 ChatGPT 风格前端，支持流式问答体验

## 2. 范围定义

### 2.1 In Scope

- 单库或多库 MySQL 的表级 CRUD
- NL（自然语言）到 SQL 的受控生成与执行
- 对话级和用户级记忆管理
- 可回滚操作（事务内）与补偿回滚（事务外）
- 审计日志、操作追踪、错误处理
- Web 前端聊天界面（会话列表、消息流、撤销入口）
- 流式响应能力（SSE 优先，可扩展 WebSocket）

### 2.2 Out of Scope（首期可不做）

- 自动数据建模（DDL 全自动变更）
- 超大规模分布式事务协调（跨系统 XA）
- 完全开放式 SQL（不经策略校验直连执行）

## 3. 总体架构

建议采用“前端体验层 + 接入层 + 编排层 + 工具层 + 状态层 + 安全治理层”的分层结构：

1. **前端体验层（Web Chat UI）**
   - ChatGPT 风格对话窗口（逐字/逐段流式显示）
   - 支持多会话切换、历史回放、重试和撤销按钮
   - 支持 SQL 执行结果卡片化展示（表格/提示/风险确认）

2. **接入层（API / Chat Gateway）**
   - 接收用户消息、鉴权、路由到指定会话
   - 维护 `user_id`、`session_id`、`message_id`
   - 提供流式通道：`/v1/chat/stream`（SSE）

3. **Agent 编排层（Orchestrator）**
   - 意图识别：查询 / 新增 / 修改 / 删除 / 撤销 / 解释
   - 任务拆解：先规划后执行（Plan -> Validate -> Execute）
   - 工具调用：Schema 检索、SQL 生成、SQL 校验、SQL 执行、事务控制

4. **数据库工具层（DB Tooling）**
   - Schema Reader：读取表结构、索引、字段注释
   - SQL Guard：语法检查、权限校验、风险检测（如全表更新/删除）
   - Executor：事务执行器（BEGIN / COMMIT / ROLLBACK）
   - Audit Writer：写入审计日志与操作快照

5. **记忆与状态层（Memory & State）**
   - 对话短期记忆：当前 session 的上下文、最近 SQL、结果摘要
   - 长期记忆：用户偏好（常用表、口径、字段别名）
   - 操作日志：每一步的计划、SQL、执行结果、补偿信息

6. **安全治理层（Policy & Security）**
   - RBAC（按用户/角色/租户限制可操作库表）
   - PII 字段脱敏策略
   - 风险动作二次确认（尤其 DELETE/UPDATE 无 WHERE）
   - 限流、告警、审计追踪

## 4. 核心模块设计

## 4.1 NL2SQL（自然语言转 SQL）

建议采用“约束式生成”而非自由生成：

- 输入上下文：
  - 用户请求
  - 当前可访问 schema（白名单）
  - 会话历史摘要
  - 业务词典（同义词到字段映射）
- 输出内容：
  - `intent`（CRUD / rollback / explain）
  - `sql_candidate`
  - `risk_level`
  - `reasoning_summary`（可给用户解释）
- 校验链路：
  - SQL AST 解析
  - 表/字段权限校验
  - 风险规则校验
  - 参数化改写（防注入）

## 4.2 上下文记忆设计

记忆分三层：

- **L1：会话短期记忆（Session Memory）**
  - 保存最近 N 轮问答摘要
  - 保存上一步 SQL、影响行数、结果集摘要
  - TTL 可设 24h 或按业务自定义

- **L2：用户长期记忆（User Memory）**
  - 常用表/字段偏好
  - 默认筛选条件偏好（例如“本月”）
  - 表述习惯映射（例如“客户编号” -> `customer_id`）

- **L3：操作记忆（Operation Ledger）**
  - 每一次执行的事务 ID、SQL、前后镜像/补偿 SQL
  - 是否可撤销、撤销窗口（如 10 分钟内）

隔离键建议统一为：

- `tenant_id`（如有多租户）
- `user_id`
- `session_id`
- `conversation_thread_id`（可选，支持会话分支）

## 4.3 回滚机制设计（重点）

回滚分两类：

1. **事务内回滚（强一致，优先）**
   - 对单次多 SQL 操作包裹事务
   - 用户确认后 `COMMIT`
   - 用户在提交前说“撤销”则 `ROLLBACK`

2. **事务外补偿回滚（已提交场景）**
   - 对每次 UPDATE/DELETE 记录“变更前镜像”或生成补偿 SQL
   - 当用户说“上一步有误，撤销”时，触发补偿事务
   - 补偿也需权限校验与审计记录

推荐策略：

- 首期默认“高风险操作采用二阶段确认”：
  - 阶段 1：生成执行计划 + 预估影响行数 + 请求确认
  - 阶段 2：用户确认后执行并提交
- 对 INSERT/UPDATE/DELETE 必须记录 `operation_id`，用于精准撤销

## 4.4 审计与可观测性

每次操作至少记录：

- 请求原文、解析意图、最终 SQL、绑定参数
- 执行耗时、影响行数、执行状态
- 事务 ID、operation_id、是否回滚/补偿
- 操作发起用户与会话标识

同时暴露监控指标：

- 成功率、失败率、回滚率
- 高风险 SQL 拦截次数
- 平均响应时间与 P95/P99

## 4.5 流式问答与前端协议设计

推荐采用 SSE（Server-Sent Events）作为首期流式协议，原因是实现简单、兼容性高、适合单向 token 推送。

- **前端到后端**
  - `POST /v1/chat/messages`：提交用户消息并创建任务
  - `GET /v1/chat/stream?session_id=...&message_id=...`：订阅流式输出
- **后端到前端（SSE 事件）**
  - `event: token`：增量文本片段
  - `event: tool_status`：工具执行阶段（如“正在校验 SQL”）
  - `event: risk_confirm`：高风险操作确认请求
  - `event: result`：最终结构化结果（含 SQL 摘要、影响行数）
  - `event: done`：流结束
  - `event: error`：错误信息
- **前端交互细节**
  - 打字机效果 + 自动滚动
  - 中途停止生成（取消请求）
  - 失败自动重连与消息补偿拉取
  - 支持“上一条操作撤销”快捷入口

## 5. 数据表设计（建议）

可新增以下业务支撑表（位于 agent_control 库）：

- `agent_sessions`
  - `session_id`, `user_id`, `tenant_id`, `status`, `created_at`, `updated_at`
- `agent_messages`
  - `message_id`, `session_id`, `role`, `content`, `created_at`
- `agent_operations`
  - `operation_id`, `session_id`, `user_id`, `intent`, `sql_text`, `params_json`,
  - `tx_id`, `risk_level`, `affected_rows`, `status`, `created_at`
- `agent_operation_snapshots`
  - `snapshot_id`, `operation_id`, `table_name`, `before_image_json`, `after_image_json`
- `agent_rollbacks`
  - `rollback_id`, `source_operation_id`, `rollback_sql`, `status`, `created_at`
- `agent_memory_longterm`
  - `user_id`, `memory_key`, `memory_value_json`, `updated_at`

## 6. 关键流程（时序）

### 6.1 普通 CRUD

1. 用户输入自然语言请求  
2. Agent 读取会话记忆 + schema  
3. 生成 SQL 候选 + 风险评级  
4. SQL Guard 校验（权限/注入/风险）  
5. 低风险直接执行，高风险先确认  
6. 返回结果摘要并写入操作记忆  

### 6.2 用户触发“上一步撤销”

1. 用户表达撤销意图（如“刚才那步改错了，撤回”）  
2. Agent 根据 `session_id + user_id` 定位最近可撤销 `operation_id`  
3. 若事务未提交：直接 ROLLBACK  
4. 若已提交：加载快照生成补偿 SQL 并执行  
5. 写入 `agent_rollbacks`，反馈撤销结果  

## 7. 风险与防护

- **误删/误改风险**：禁止无 WHERE 的 UPDATE/DELETE 直接执行
- **权限越权风险**：库、表、字段三级白名单 + 角色控制
- **Prompt 注入风险**：系统提示与用户输入隔离；不信任用户拼接 SQL
- **并发覆盖风险**：关键更新语句使用版本号/时间戳乐观锁
- **数据泄露风险**：敏感字段脱敏返回，审计日志加密存储

## 8. 技术选型建议

- 语言：Python（与生态和 Agent 框架适配）
- 框架：
  - Agent 编排：LangGraph / 自研状态机
  - LLM 调用：支持函数调用（tool calling）的模型服务
  - MySQL 驱动：SQLAlchemy + PyMySQL
- 存储：
  - 业务库：MySQL
  - 记忆检索：可选 Redis（短期）+ 向量库（长期语义记忆，可二期）
- 可观测性：OpenTelemetry + Prometheus + Grafana

## 9. MVP 实施计划（6 周，含前端流式）

### 第 1 周：后端基础能力

- 完成会话模型、用户会话隔离、消息存储
- 打通 schema 读取与受控 SQL 执行器
- 完成 SELECT 场景的 NL2SQL + 权限校验

### 第 2 周：写操作与安全

- 支持 INSERT/UPDATE/DELETE
- 加入高风险操作确认机制
- 上线 SQL Guard（注入防护、危险语句拦截）

### 第 3 周：记忆与回滚

- 完成 Session Memory 与 User Memory
- 实现 operation ledger 与快照记录
- 实现事务内回滚与事务外补偿回滚

### 第 4 周：流式后端能力

- 实现 `chat messages + SSE stream` 双接口
- 实现 token/tool_status/result/done 事件协议
- 接入高风险确认事件回传

### 第 5 周：前端 Chat 页面

- 实现 ChatGPT 风格聊天 UI（会话栏 + 消息区 + 输入区）
- 对接 SSE 流，完成增量渲染与停止生成
- 实现结果卡片（SQL 摘要、影响行数、错误提示、撤销入口）

### 第 6 周：联调与上线准备

- 压测、错误注入测试、回滚演练
- 完成前后端联调、审计看板与告警
- 灰度发布与回归测试

## 10. 验收标准（MVP）

- 用户可通过自然语言完成核心 CRUD，成功率 >= 90%
- 会话与用户记忆隔离正确率 100%
- 支持“上一步撤销”，可撤销成功率 >= 95%（在可撤销窗口内）
- 高风险 SQL 拦截率 100%
- 所有执行操作均可审计追溯
- 流式首 token 延迟（TTFT）<= 1.5s（内网目标）
- 流式中断恢复成功率 >= 99%

## 11. 后续演进方向（二期）

- 多数据源支持（PostgreSQL / SQL Server）
- 复杂分析问答（多表 JOIN 自动规划）
- 自然语言审批流（高危操作需审批人确认）
- 智能学习用户习惯，动态优化 SQL 生成策略

## 12. V2 方向：不规则 CRUD 兼容 Agent（重点）

为满足“非模板化、复杂语义、跨表聚合、口语化表达”的真实场景，V2 将从“关键词模板 SQL”升级为“语义驱动 + 工具编排”架构。

### 12.1 目标定义

- 支持不规则查询：多条件、多表 JOIN、聚合、分组、排序、时间窗口
- 支持不规则写操作：复杂筛选更新、批量变更、先预览后确认
- 保持可控：所有 SQL 仍需通过 SQL Guard、权限和确认流程
- 保持可回滚：写操作统一快照化与补偿化

### 12.2 架构主线（ReAct/Plan-Execute）

1. **语义理解层（NL -> IR）**
   - 将自然语言先转为中间表示（IR），如 `intent/entities/filters/metrics/group_by`
   - 外置术语词典与指标词典，避免写死字段

2. **Schema 关系规划层**
   - 读取表结构、外键和候选 JOIN 路径
   - 规划器先产出“可解释执行计划”，再产 SQL 候选

3. **候选生成与校验层**
   - 规则规划 + LLM few-shot 规划双路并存（策略路由）
   - SQL Guard 作为统一兜底（注入、越权、无 WHERE 写入等）

4. **执行与反馈层**
   - SELECT：执行后返回结果摘要 + 可解释说明
   - 写操作：`plan -> confirm -> execute`，并记录 operation + snapshot
   - SSE 返回 Thought/Action/Observation 风格事件，便于前端展示

### 12.3 不规则 CRUD 的最小落地能力

- **不规则查询**：支持“谁的课、多少分以上、按班级统计”等语义组合
- **不规则写入**：支持“满足某条件集合的批量更新/删除”并强制确认
- **失败自恢复**：SQL 执行报错时，将错误反馈给规划器进行一次自动修正重试

### 12.4 新验收标准（V2）

- 非模板查询成功率（复杂 JOIN/聚合）>= 80%
- 高风险写操作误执行率 = 0（未确认不可执行）
- 自动修正重试后成功率 >= 60%（针对可修复 SQL 错误）
- 所有写操作具备可回滚依据（operation + snapshot 完整率 100%）

### 12.5 开发节奏建议

- **阶段 A**：IR 与术语/指标外置化（去硬编码）
- **阶段 B**：JOIN 路径规划与复杂 SELECT 稳定执行
- **阶段 C**：写操作编排增强（确认、快照、补偿回滚）
- **阶段 D**：错误自修复与评测体系（离线样本 + 在线观测）

---

如果你确认这版方案方向 OK，下一步可以继续输出：

1. 更细的“系统设计说明书”（接口定义、状态机、异常码）  
2. 可直接开工的前后端项目脚手架与目录结构  
3. MVP 的数据库建表 SQL、流式接口定义与核心伪代码  
