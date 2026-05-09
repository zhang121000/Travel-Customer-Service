CREATE DATABASE IF NOT EXISTS meta DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE meta;

CREATE TABLE IF NOT EXISTS table_info (
    id VARCHAR(100) NOT NULL PRIMARY KEY COMMENT '表ID，使用表名作为主键',
    name VARCHAR(100) NOT NULL COMMENT '表名',
    role VARCHAR(50) NOT NULL COMMENT '表角色：fact=事实表，dimension=维度表',
    description TEXT COMMENT '表描述',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='表元数据信息';

CREATE TABLE IF NOT EXISTS column_info (
    id VARCHAR(200) NOT NULL PRIMARY KEY COMMENT '字段ID，格式：表名.字段名',
    name VARCHAR(100) NOT NULL COMMENT '字段名',
    type VARCHAR(50) NOT NULL COMMENT '字段类型',
    role VARCHAR(50) NOT NULL COMMENT '字段角色：dimension=维度，measure=度量',
    examples JSON COMMENT '字段示例值列表',
    description TEXT COMMENT '字段描述',
    alias JSON COMMENT '字段别名列表',
    table_id VARCHAR(100) NOT NULL COMMENT '所属表ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_column_info_table_id (table_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='字段元数据信息';

CREATE TABLE IF NOT EXISTS metric_info (
    id VARCHAR(100) NOT NULL PRIMARY KEY COMMENT '指标ID，使用指标名作为主键',
    name VARCHAR(100) NOT NULL COMMENT '指标名',
    description TEXT COMMENT '指标描述',
    relevant_columns JSON COMMENT '关联字段ID列表',
    alias JSON COMMENT '指标别名列表',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='指标元数据信息';

CREATE TABLE IF NOT EXISTS column_metric (
    column_id VARCHAR(200) NOT NULL COMMENT '字段ID',
    metric_id VARCHAR(100) NOT NULL COMMENT '指标ID',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (column_id, metric_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='字段-指标关联关系';

-- ============================================================
-- 会话历史
-- ============================================================

CREATE TABLE IF NOT EXISTS conversation (
    id VARCHAR(36) NOT NULL PRIMARY KEY COMMENT '会话UUID',
    title VARCHAR(200) NULL COMMENT '会话标题，可取首条用户消息',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='问数会话';

CREATE TABLE IF NOT EXISTS conversation_message (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '消息ID',
    conversation_id VARCHAR(36) NOT NULL COMMENT '所属会话ID',
    role VARCHAR(20) NOT NULL COMMENT '角色枚举：user=用户，assistant=助手',
    message_type VARCHAR(20) NOT NULL COMMENT '消息类型：text=文本，steps=步骤，sql=SQL，table=表格，error=错误',
    content JSON NOT NULL COMMENT '消息内容，结构与前端message对象的type对应字段一致',
    seq INT UNSIGNED NOT NULL COMMENT '消息在会话中的序号，从1开始',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_msg_conversation (conversation_id, seq),
    CONSTRAINT fk_msg_conversation FOREIGN KEY (conversation_id) REFERENCES conversation (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会话消息';
