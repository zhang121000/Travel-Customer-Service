"""槽位提取器 - 从用户消息中提取结构化信息"""

from __future__ import annotations

import json
import logging

from ..llm.client import ChatMessage, get_llm_client
from .manager import TASK_SLOT_SCHEMAS, TaskType

logger = logging.getLogger(__name__)

# 意图到任务类型的映射
_INTENT_TO_TASK: dict[str, TaskType] = {
    "order_query": TaskType.ORDER_QUERY,
    "trip_query": TaskType.TRIP_QUERY,
    "refund_apply": TaskType.REFUND_APPLY,
    "complaint": TaskType.COMPLAINT,
}


def _build_extract_prompt(
    user_message: str,
    intent: str,
    slot_definitions: dict,
    existing_slots: dict,
) -> str:
    """构建槽位提取的 system prompt"""
    # 将槽位定义序列化为可读描述
    slot_desc_lines = []
    for name, desc in slot_definitions.items():
        slot_desc_lines.append(f"- {name}: {desc}")

    slot_descriptions = "\n".join(slot_desc_lines)

    existing_section = ""
    if existing_slots:
        existing_section = f"\n\n## 已有槽位 (不要重复提取这些，除非用户提供了新值)\n{json.dumps(existing_slots, ensure_ascii=False)}"

    return f"""你是一个智能旅游客服系统的槽位提取器。请从用户消息中提取结构化槽位信息。

## 当前意图
{intent}

## 需要提取的槽位
{slot_descriptions}
{existing_section}

## 输出格式
严格输出 JSON，不要输出其他内容:
{{"slots": {{"槽位名": "提取到的值", ...}}, "has_new_slots": true/false}}

## 规则
1. 从用户消息中提取与槽位相关的值，包括直接提及和间接表达
2. 退款原因(reason)：用户描述的任何退款理由都应提取，如"行程取消了"、"不想去了"、"时间冲突"等
3. 如果用户消息中确实没有提到任何槽位信息，返回 {{"slots": {{}}, "has_new_slots": false}}
4. 不要猜测或编造槽位值
5. 对已有槽位，只有当用户明确提供了新值时才覆盖
6. order_no 应保留原始格式（如 ORD20240101001）
7. refund_amount 提取数字值（字符串形式）
8. travel_date 保留用户说的日期原文"""


# 各槽位的中文描述（用于 prompt 构建）
_SLOT_DESCRIPTIONS: dict[str, dict[str, str]] = {
    TaskType.ORDER_QUERY.value: {
        "order_no": "订单号，格式通常为 ORD 开头",
    },
    TaskType.TRIP_QUERY.value: {
        "order_no": "订单号，格式通常为 ORD 开头",
        "travel_date": "出行日期，用户提到的具体日期",
    },
    TaskType.REFUND_APPLY.value: {
        "order_no": "订单号，格式通常为 ORD 开头",
        "reason": "退款原因，用户描述的退款理由",
        "refund_amount": "退款金额，数字",
        "product_name": "要退款的商品名称，如酒店名、景点名、航班号等",
    },
    TaskType.COMPLAINT.value: {
        "ticket_type": "工单类型，如：服务质量、商品问题、其他",
        "description": "问题描述，用户描述的问题详情",
        "order_no": "订单号（可选），格式通常为 ORD 开头",
    },
}


class SlotExtractor:
    """槽位提取器"""

    async def extract(
        self,
        user_message: str,
        intent: str,
        existing_slots: dict | None = None,
    ) -> dict:
        """
        从用户消息中提取槽位

        Args:
            user_message: 用户消息
            intent: 识别到的意图
            existing_slots: 已有的槽位

        Returns:
            dict: 新提取的槽位
        """
        if existing_slots is None:
            existing_slots = {}

        # 非业务意图不提取槽位
        task_type = _INTENT_TO_TASK.get(intent)
        if task_type is None:
            return {}

        schema = TASK_SLOT_SCHEMAS.get(task_type)
        if schema is None:
            return {}

        # 合并 required + optional 作为需要提取的槽位定义
        all_slots = list(schema["required"]) + list(schema.get("optional", []))
        intent_key = task_type.value
        slot_defs = {
            name: _SLOT_DESCRIPTIONS.get(intent_key, {}).get(name, name)
            for name in all_slots
        }

        # 过滤掉已经 confirmed 的槽位
        slots_to_extract = {
            name: desc
            for name, desc in slot_defs.items()
            if existing_slots.get(f"{name}_status") != "confirmed"
        }
        if not slots_to_extract:
            return {}

        # 过滤 existing_slots，只传值不传 status
        existing_values = {
            k: v for k, v in existing_slots.items()
            if not k.endswith("_status") and v
        }

        client = get_llm_client()
        system_prompt = _build_extract_prompt(
            user_message, intent, slots_to_extract, existing_values,
        )

        messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=user_message),
        ]

        try:
            response = await client.chat_completion(
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.1,
            )
            result = json.loads(response.content)
            logger.info("槽位提取 LLM 原始返回: %s", result)
        except (json.JSONDecodeError, Exception) as e:
            logger.warning("槽位提取 LLM 返回解析失败: %s", e)
            return {}

        extracted = result.get("slots", {})
        if not isinstance(extracted, dict):
            return {}

        # 只保留合法的槽位名
        valid_names = set(slot_defs.keys())
        cleaned = {}
        for name, value in extracted.items():
            if name in valid_names and value is not None and str(value).strip():
                cleaned[name] = str(value).strip()

        logger.info("槽位提取结果: 输入=%s 提取=%s 清洗后=%s", existing_slots, extracted, cleaned)
        return cleaned
