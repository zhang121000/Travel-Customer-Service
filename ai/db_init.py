"""自动建表 - 启动时检测并创建 AI 客服所需的表"""

import logging

from app.database import execute, fetch_one

logger = logging.getLogger(__name__)

_TABLES = {
    "conversations": """
        CREATE TABLE IF NOT EXISTS conversations (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            conversation_id VARCHAR(64) UNIQUE NOT NULL,
            user_id BIGINT NOT NULL,
            title VARCHAR(255),
            status_code VARCHAR(20) DEFAULT 'active',
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            INDEX idx_user_id (user_id),
            INDEX idx_status_code (status_code)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "messages": """
        CREATE TABLE IF NOT EXISTS messages (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            conversation_id VARCHAR(64) NOT NULL,
            role VARCHAR(20) NOT NULL COMMENT 'user/assistant/system',
            content TEXT NOT NULL,
            metadata JSON COMMENT '存储意图、槽位等元数据',
            created_at DATETIME NOT NULL,
            INDEX idx_conversation_id (conversation_id),
            INDEX idx_created_at (created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "dialogue_states": """
        CREATE TABLE IF NOT EXISTS dialogue_states (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            conversation_id VARCHAR(64) UNIQUE NOT NULL,
            current_task VARCHAR(50) COMMENT '当前任务流程',
            last_intent VARCHAR(50) COMMENT '上一轮识别到的意图',
            slots JSON COMMENT '已收集的槽位',
            pending_tasks JSON COMMENT '暂存的任务栈',
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "tickets": """
        CREATE TABLE IF NOT EXISTS tickets (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            ticket_no VARCHAR(64) UNIQUE NOT NULL COMMENT '工单编号',
            user_id BIGINT NOT NULL COMMENT '用户ID',
            ticket_type VARCHAR(50) NOT NULL COMMENT '工单类型：服务质量/商品问题/退改问题/安全问题/其他',
            description TEXT NOT NULL COMMENT '问题描述',
            order_no VARCHAR(64) COMMENT '关联订单号（可选）',
            status_code VARCHAR(20) DEFAULT 'pending' COMMENT '状态：pending/processing/resolved/closed',
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            INDEX idx_user_id (user_id),
            INDEX idx_order_no (order_no),
            INDEX idx_status_code (status_code)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
}


def ensure_tables() -> None:
    """检测并创建 AI 客服所需的表"""
    for table_name, ddl in _TABLES.items():
        row = fetch_one(
            "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
            (table_name,),
        )
        if row:
            logger.info("表 %s 已存在，跳过", table_name)
            continue
        execute(ddl)
        logger.info("表 %s 创建成功", table_name)
    logger.info("AI 客服数据表初始化完成")
