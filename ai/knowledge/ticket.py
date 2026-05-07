"""工单处理 - 将投诉/工单信息写入 tickets 表"""

from __future__ import annotations

import logging

from app.database import async_execute, async_fetch_one

from ..utils import _make_no, _now

logger = logging.getLogger(__name__)


async def create_ticket(
    user_id: int,
    ticket_type: str,
    description: str,
    order_no: str | None = None,
) -> dict:
    """
    为用户创建工单。

    Args:
        user_id: 用户 ID
        ticket_type: 工单类型（服务质量/商品问题/退改问题/安全问题/其他）
        description: 问题描述
        order_no: 关联订单号（可选）

    Returns:
        dict: {"success": bool, "message": str, "ticket_no": str | None}
    """
    # 1. 如果提供了订单号，验证订单存在且属于当前用户
    if order_no:
        order = await async_fetch_one(
            "SELECT id, user_id FROM orders WHERE order_no = %s",
            (order_no,),
        )
        if order is None:
            return {"success": False, "message": f"订单 {order_no} 不存在", "ticket_no": None}
        if order["user_id"] != user_id:
            return {"success": False, "message": f"订单 {order_no} 不属于当前用户", "ticket_no": None}

    # 2. 创建工单
    now = _now()
    ticket_no = _make_no("TK")
    await async_execute(
        """
        INSERT INTO tickets (ticket_no, user_id, ticket_type, description, order_no, status_code, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, 'pending', %s, %s)
        """,
        (ticket_no, user_id, ticket_type, description, order_no, now, now),
    )

    logger.info("工单创建成功: %s 用户=%s 类型=%s 订单=%s", ticket_no, user_id, ticket_type, order_no)

    # 3. 生成处理预期提示
    order_hint = f"（关联订单 {order_no}）" if order_no else ""
    return {
        "success": True,
        "message": f"工单已提交，编号 {ticket_no}{order_hint}，类型：{ticket_type}，预计 1-3 个工作日处理。我们会尽快为您跟进。",
        "ticket_no": ticket_no,
    }
