-- =========================================================
-- Agent Control Database Initialization (MySQL 8.0+)
-- =========================================================

CREATE DATABASE IF NOT EXISTS agent_control
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_general_ci;

USE agent_control;

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS agent_memory_longterm;
DROP TABLE IF EXISTS agent_rollbacks;
DROP TABLE IF EXISTS agent_operation_snapshots;
DROP TABLE IF EXISTS agent_operations;
DROP TABLE IF EXISTS agent_messages;
DROP TABLE IF EXISTS agent_sessions;

SET FOREIGN_KEY_CHECKS = 1;

-- 会话表
CREATE TABLE agent_sessions (
  session_id      VARCHAR(64) PRIMARY KEY,
  user_id         VARCHAR(64) NOT NULL,
  tenant_id       VARCHAR(64) NOT NULL DEFAULT 'default',
  status          VARCHAR(32) NOT NULL DEFAULT 'active',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_agent_sessions_user_id (user_id),
  KEY idx_agent_sessions_tenant_id (tenant_id)
) ENGINE=InnoDB COMMENT='Agent 会话主表';

-- 消息表
CREATE TABLE agent_messages (
  message_id      VARCHAR(64) PRIMARY KEY,
  session_id      VARCHAR(64) NOT NULL,
  role            VARCHAR(32) NOT NULL,
  content         TEXT NOT NULL,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_agent_messages_session_id (session_id)
) ENGINE=InnoDB COMMENT='Agent 对话消息';

-- 操作表（SQL 执行/计划记录）
CREATE TABLE agent_operations (
  operation_id    VARCHAR(64) PRIMARY KEY,
  session_id      VARCHAR(64) NOT NULL,
  user_id         VARCHAR(64) NOT NULL,
  intent          VARCHAR(32) NOT NULL,
  sql_text        TEXT NOT NULL,
  params_json     JSON NOT NULL,
  tx_id           VARCHAR(64) NULL,
  risk_level      VARCHAR(16) NOT NULL DEFAULT 'low',
  affected_rows   INT NOT NULL DEFAULT 0,
  status          VARCHAR(32) NOT NULL DEFAULT 'success',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_agent_operations_session_id (session_id),
  KEY idx_agent_operations_user_id (user_id),
  KEY idx_agent_operations_tx_id (tx_id)
) ENGINE=InnoDB COMMENT='Agent 操作审计';

-- 操作快照表（回滚支持）
CREATE TABLE agent_operation_snapshots (
  snapshot_id         VARCHAR(64) PRIMARY KEY,
  operation_id        VARCHAR(64) NOT NULL,
  table_name          VARCHAR(128) NOT NULL,
  before_image_json   JSON NULL,
  after_image_json    JSON NULL,
  KEY idx_agent_operation_snapshots_operation_id (operation_id)
) ENGINE=InnoDB COMMENT='操作前后镜像';

-- 回滚记录表
CREATE TABLE agent_rollbacks (
  rollback_id         VARCHAR(64) PRIMARY KEY,
  source_operation_id VARCHAR(64) NOT NULL,
  rollback_sql        TEXT NOT NULL,
  status              VARCHAR(32) NOT NULL DEFAULT 'success',
  created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_agent_rollbacks_source_operation_id (source_operation_id)
) ENGINE=InnoDB COMMENT='回滚执行记录';

-- 长期记忆表
CREATE TABLE agent_memory_longterm (
  id                  INT PRIMARY KEY AUTO_INCREMENT,
  user_id             VARCHAR(64) NOT NULL,
  memory_key          VARCHAR(128) NOT NULL,
  memory_value_json   JSON NOT NULL,
  updated_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_agent_memory_longterm_user_id (user_id),
  KEY idx_agent_memory_longterm_memory_key (memory_key)
) ENGINE=InnoDB COMMENT='长期记忆';

-- 常用检查
-- SHOW TABLES;
-- SELECT COUNT(*) FROM agent_sessions;
