"""退款处理 - 将退款申请写入 refund_requests 表"""

from __future__ import annotations

import logging

from app.database import async_execute, async_fetch_all, async_fetch_one

from ..utils import _make_no, _now

logger = logging.getLogger(__name__)


async def create_refund_request(
    user_id: int,
    order_no: str,
    reason: str,
    requested_amount: float | None = None,
    product_name: str | None = None,
) -> dict:
    """
    为用户创建退款申请。

    Args:
        user_id: 用户 ID
        order_no: 订单号（如 ORD20240501010）
        reason: 退款原因
        requested_amount: 退款金额，为空则退全额
        product_name: 商品名称关键字，用于多明细订单时匹配具体退款项

    Returns:
        dict: {"success": bool, "message": str, "refund_request_no": str | None}
    """
    # 1. 查找订单
    order = await async_fetch_one(
        "SELECT id, order_no, user_id, status_code FROM orders WHERE order_no = %s",
        (order_no,),
    )
    if order is None:
        return {"success": False, "message": f"订单 {order_no} 不存在", "refund_request_no": None}
    if order["user_id"] != user_id:
        return {"success": False, "message": f"订单 {order_no} 不属于当前用户", "refund_request_no": None}
    if order["status_code"] not in ("paid", "ticketed", "completed", "in_progress"):
        return {"success": False, "message": f"订单 {order_no} 当前状态不允许退款（{order['status_code']}）", "refund_request_no": None}

    # 2. 查找可退款的订单明细
    items = await async_fetch_all(
        """
        SELECT id, product_name, sale_amount, refunded_amount, status_code
        FROM order_items
        WHERE order_id = %s AND user_id = %s AND status_code IN ('paid', 'ticketed', 'completed')
        ORDER BY id
        """,
        (order["id"], user_id),
    )
    if not items:
        return {"success": False, "message": f"订单 {order_no} 没有可退款的明细", "refund_request_no": None}

    # 3. 选择可退款明细
    if len(items) == 1:
        item = items[0]
    elif product_name:
        # 多明细时按商品名称匹配
        matched = [i for i in items if product_name.lower() in i["product_name"].lower()]
        if len(matched) == 1:
            item = matched[0]
        elif len(matched) > 1:
            names = "、".join(i["product_name"] for i in matched)
            return {"success": False, "message": f"找到多个匹配的商品（{names}），请提供更具体的商品名称", "refund_request_no": None}
        else:
            names = "、".join(i["product_name"] for i in items)
            return {"success": False, "message": f"未找到匹配的商品。可退款的商品有：{names}，请确认后重试", "refund_request_no": None}
    else:
        # 多明细且未指定商品，要求用户澄清
        names = "、".join(i["product_name"] for i in items)
        return {"success": False, "message": f"该订单包含多个商品（{names}），请说明要退哪个商品", "refund_request_no": None}
    refunded = float(item["refunded_amount"] or 0)
    remaining = float(item["sale_amount"]) - refunded
    if remaining <= 0:
        return {"success": False, "message": f"订单明细 {item['product_name']} 已全额退款", "refund_request_no": None}

    # 4. 检查是否有进行中的退款
    in_progress = await async_fetch_one(
        """
        SELECT id FROM refund_requests
        WHERE order_item_id = %s AND user_id = %s AND status_code IN ('pending', 'approved')
        LIMIT 1
        """,
        (item["id"], user_id),
    )
    if in_progress:
        return {"success": False, "message": "该订单已有退款申请正在处理中", "refund_request_no": None}

    # 5. 确定退款金额
    amount = min(requested_amount, remaining) if requested_amount else remaining
    amount = round(amount, 2)

    # 6. 创建退款申请
    now = _now()
    refund_no = _make_no("RR")
    await async_execute(
        """
        INSERT INTO refund_requests
            (refund_request_no, order_id, order_item_id, user_id, requested_amount,
             approved_amount, reason, status_code, requested_at, processed_at, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, NULL, %s, 'pending', %s, NULL, %s, %s)
        """,
        (refund_no, order["id"], item["id"], user_id, amount, reason, now, now, now),
    )

    logger.info("退款申请创建成功: %s 订单=%s 明细=%s 金额=%.2f 原因=%s", refund_no, order_no, item["id"], amount, reason)

    return {
        "success": True,
        "message": f"退款申请已提交，单号 {refund_no}，退款金额 {amount:.2f} 元，预计 3-5 个工作日处理",
        "refund_request_no": refund_no,
    }
