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
    "dialogue_states_v2": """
        CREATE TABLE IF NOT EXISTS dialogue_states_v2 (
            sender_id VARCHAR(255) PRIMARY KEY COMMENT '用户唯一标识',
            state_json TEXT NOT NULL COMMENT '完整对话状态 JSON'
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    "faq_entries": """
        CREATE TABLE IF NOT EXISTS faq_entries (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            category VARCHAR(50) NOT NULL COMMENT '分类',
            question VARCHAR(255) NOT NULL COMMENT '问题',
            answer TEXT NOT NULL COMMENT '答案',
            keywords VARCHAR(500) DEFAULT '' COMMENT '搜索关键词，逗号分隔',
            priority INT DEFAULT 0 COMMENT '优先级，越大越靠前',
            status_code VARCHAR(20) DEFAULT 'active' COMMENT '状态',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_status (status_code),
            INDEX idx_category (category),
            INDEX idx_keywords (keywords)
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

    _seed_faq()
    logger.info("AI 客服数据表初始化完成")


def _seed_faq() -> None:
    """Seed the FAQ table with built-in entries if empty."""
    count_row = fetch_one("SELECT COUNT(*) AS cnt FROM faq_entries")
    if count_row and count_row.get("cnt", 0) > 0:
        return

    entries = [
        ("退改政策", "退款政策", "订单未使用可申请退款。出行前72小时免费取消，72小时内收取10%手续费。已使用的订单不支持退款。", "退款,退票,取消", 10),
        ("退改政策", "退改规则", "酒店：入住前24小时免费取消；景区：游玩当天不可退；机票：按航空公司规定执行。", "退票,取消,改签,退改", 9),
        ("预订规则", "预订规则", "预订时需提供真实姓名和证件信息。部分商品需要出行人信息。", "预订,下单,订票", 8),
        ("支付", "支付方式", "支持支付宝、微信支付、银联支付。", "支付,付款,微信,支付宝", 7),
        ("会员", "会员积分", "消费1元=1积分，100积分可抵扣1元。积分不可转让。", "积分,会员", 6),
        ("发票", "发票开具", "订单完成后可在订单详情页申请电子发票。", "发票,开发票", 5),
        ("客服", "客服电话", "如需人工帮助，请拨打客服热线 400-xxx-xxxx。", "客服,人工,电话,投诉", 8),
        ("保险", "旅游保险", "平台提供国内旅游意外险和境外旅游保险，建议出行前购买。保险可在下单时勾选，也可在订单详情中补购。保障内容包括意外伤害、医疗费用、航班延误等。", "保险,意外险", 7),
        ("出行须知", "行李规定", "国内航班经济舱一般可携带一件手提行李（不超过5kg）和一件托运行李（不超过20kg）。国际航班以航空公司规定为准。火车无行李重量硬性限制，但建议不超过20kg。", "行李,托运", 6),
        ("出行须知", "签证信息", "国内出行无需签证。出境游请提前办理目的地国家签证，部分国家支持落地签或免签。建议出发前至少提前30天办理。", "签证", 5),
        ("出行须知", "儿童票", "景区：1.2米以下儿童免票，1.2-1.5米半价。机票：2-12岁儿童票一般为成人票价的50%。火车：1.2米以下免票，1.2-1.5米半价。", "儿童,小孩,孩子", 6),
        ("退改政策", "退票手续费", "机票退票手续费因航空公司和舱位不同，一般为票价的5%-30%。火车票退票费：开车前48小时以上免费，24-48小时收取5%，24小时内收取10%。", "退票,手续费,退票费", 8),
        ("出行须知", "酒店入住", "入住时间一般为14:00后，退房时间为12:00前。入住时需出示预订人身份证件。部分酒店支持提前入住或延迟退房，需提前联系酒店确认。", "入住,退房,酒店", 7),
        ("退改政策", "改签规则", "机票改签需在航班起飞前申请，费用根据航空公司规定。火车票可在开车前改签一次，不收取手续费。", "改签,改期", 8),
        ("优惠", "优惠券使用", "优惠券在结算页面自动匹配，每笔订单限用一张。部分优惠券有最低消费要求和有效期限制。", "优惠,优惠券,折扣,促销", 7),
    ]

    for category, question, answer, keywords, priority in entries:
        execute(
            "INSERT INTO faq_entries (category, question, answer, keywords, priority, status_code) "
            "VALUES (%s, %s, %s, %s, %s, 'active')",
            (category, question, answer, keywords, priority),
        )

    logger.info("FAQ 种子数据已插入 %d 条", len(entries))
