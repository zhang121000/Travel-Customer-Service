"""意图类型定义与分类器"""

from __future__ import annotations

import json
import logging
from enum import Enum

from ..llm.client import ChatMessage, get_llm_client

logger = logging.getLogger(__name__)


class IntentType(str, Enum):
    PRODUCT_QUERY = "product_query"    # 产品咨询（酒店/景区/交通）
    ORDER_QUERY = "order_query"        # 订单查询
    TRIP_QUERY = "trip_query"          # 出行信息查询
    REFUND_APPLY = "refund_apply"      # 退款申请
    COMPLAINT = "complaint"            # 投诉/工单提交
    CANCEL = "cancel"                  # 取消当前任务
    CHITCHAT = "chitchat"              # 闲聊兜底


INTENT_DESCRIPTIONS: dict[IntentType, str] = {
    IntentType.PRODUCT_QUERY: "用户询问旅游产品信息，如酒店、景区、机票、火车票等",
    IntentType.ORDER_QUERY: "用户查询订单状态、订单详情",
    IntentType.TRIP_QUERY: "用户查询出行信息，如出发时间、行程安排",
    IntentType.REFUND_APPLY: "用户申请退款或查询退款进度",
    IntentType.COMPLAINT: "用户投诉或提交工单",
    IntentType.CANCEL: "用户想要取消当前操作或任务，如说'取消'、'不要了'、'算了'、'不想了'等",
    IntentType.CHITCHAT: "非业务相关的闲聊或无法识别的意图",
}

VALID_INTENTS = {t.value for t in IntentType}

VALID_SUB_INTENTS = {
    "hotel", "scenic", "flight", "train", "car_rental",
    "restaurant", "package", "visa", "insurance", "other",
}

LOW_CONFIDENCE_THRESHOLD = 0.6


def _build_classify_prompt(user_message: str, context: str = "") -> str:
    """构建意图分类的 system prompt"""
    intent_list = "\n".join(
        f"- {t.value}: {desc}" for t, desc in INTENT_DESCRIPTIONS.items()
    )
    sub_intent_list = ", ".join(sorted(VALID_SUB_INTENTS))

    context_section = ""
    if context:
        context_section = f"\n\n对话上下文:\n{context}"

    return f"""你是一个智能旅游客服系统的意图分类器。请分析用户消息，输出 JSON 格式的分类结果。

## 可选意图
{intent_list}

## 可选子意图 (sub_intent)
当意图是 product_query 时，必须从以下子意图中选择一个: {sub_intent_list}
其他意图的 sub_intent 设为 null。

## 输出格式
严格输出 JSON，不要输出其他内容:
{{"intent": "意图类型", "confidence": 0.0-1.0的置信度, "sub_intent": "子意图或null"}}

## 规则
1. 根据用户消息的语义选择最匹配的意图
2. confidence 表示你对分类结果的确信程度
3. 如果消息含义模糊或不属于任何业务意图，设为 chitchat
4. product_query 必须附带 sub_intent，其他意图 sub_intent 为 null
{context_section}"""


class IntentClassifier:
    """意图分类器 - 通过 LLM 进行意图识别"""

    async def classify(self, user_message: str, context: str = "") -> dict:
        """
        对用户消息进行意图分类

        Args:
            user_message: 用户输入的消息
            context: 对话上下文（可选）

        Returns:
            dict: {"intent": IntentType, "confidence": float, "sub_intent": str | None}
        """
        client = get_llm_client()
        system_prompt = _build_classify_prompt(user_message, context)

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
        except (json.JSONDecodeError, Exception) as e:
            logger.warning("意图分类 LLM 返回解析失败: %s", e)
            return {
                "intent": IntentType.CHITCHAT,
                "confidence": 0.0,
                "sub_intent": None,
            }

        intent = result.get("intent", "")
        confidence = float(result.get("confidence", 0.0))
        sub_intent = result.get("sub_intent")

        # 校验 intent 是否合法
        if intent not in VALID_INTENTS:
            logger.warning("LLM 返回了非法意图: %s，回退为 chitchat", intent)
            return {
                "intent": IntentType.CHITCHAT,
                "confidence": 0.0,
                "sub_intent": None,
            }

        # 低置信度兜底为 chitchat
        if confidence < LOW_CONFIDENCE_THRESHOLD:
            logger.info("意图 %s 置信度 %.2f 低于阈值，回退为 chitchat", intent, confidence)
            return {
                "intent": IntentType.CHITCHAT,
                "confidence": confidence,
                "sub_intent": None,
            }

        # product_query 必须有合法的 sub_intent
        if intent == IntentType.PRODUCT_QUERY.value:
            if sub_intent not in VALID_SUB_INTENTS:
                sub_intent = "other"
        else:
            sub_intent = None

        return {
            "intent": IntentType(intent),
            "confidence": confidence,
            "sub_intent": sub_intent,
        }
