"""意图识别器 - 协调分类器和上下文"""

from __future__ import annotations

import logging

from .classifier import IntentClassifier, IntentType

logger = logging.getLogger(__name__)

# 意图连续性权重：当上下文中存在上一轮意图时，对相同意图的置信度加成
CONTEXT_CONTINUITY_BONUS = 0.15
# 任务连续性权重：当有进行中的任务时，对相同意图的置信度加成
TASK_CONTINUITY_BONUS = 0.20


class IntentRecognizer:
    """意图识别器 - 在分类器基础上增加上下文感知"""

    def __init__(self) -> None:
        self._classifier = IntentClassifier()

    async def recognize(
        self,
        user_message: str,
        dialogue_context: dict | None = None,
    ) -> dict:
        """
        识别用户意图，支持上下文感知

        Args:
            user_message: 用户消息
            dialogue_context: 对话上下文，可包含:
                - current_task: 当前进行中的任务意图 (str)
                - last_intent: 上一轮识别到的意图 (str)
                - history: 历史消息列表 (list[dict])

        Returns:
            dict: {"intent": IntentType, "confidence": float, "sub_intent": str | None}
        """
        context_str = ""
        current_task = ""
        last_intent = ""

        if dialogue_context:
            current_task = dialogue_context.get("current_task", "")
            last_intent = dialogue_context.get("last_intent", "")
            history = dialogue_context.get("history", [])

            # 构建传给 LLM 的上下文摘要
            context_parts = []
            if current_task:
                context_parts.append(f"当前进行中的任务: {current_task}")
            if last_intent:
                context_parts.append(f"上一轮意图: {last_intent}")
            if history:
                # 取最近 3 轮对话作为上下文
                recent = history[-6:]  # 最多 3 轮（user + assistant）
                history_lines = []
                for msg in recent:
                    role = msg.get("role", "user")
                    content = msg.get("content", "")
                    if content:
                        history_lines.append(f"{role}: {content}")
                if history_lines:
                    context_parts.append("最近对话:\n" + "\n".join(history_lines))

            context_str = "\n".join(context_parts)

        # 调用分类器获取基础结果
        result = await self._classifier.classify(user_message, context_str)

        # 上下文感知调整
        result = self._apply_context_boost(
            result,
            current_task=current_task,
            last_intent=last_intent,
        )

        return result

    def _apply_context_boost(
        self,
        result: dict,
        current_task: str,
        last_intent: str,
    ) -> dict:
        """
        根据上下文对分类结果进行置信度调整

        当存在进行中的任务或上一轮意图时，如果 LLM 返回的意图与之一致，
        提升置信度（相当于降低切换意图的倾向）。
        """
        intent = result["intent"]
        intent_value = intent.value if isinstance(intent, IntentType) else intent
        confidence = result["confidence"]

        # 已经是 chitchat 且低置信度的不做调整
        if intent_value == IntentType.CHITCHAT.value and confidence < 0.6:
            return result

        # 任务连续性：如果当前有进行中任务，且分类结果匹配该任务
        if current_task and intent_value == current_task:
            boosted = min(confidence + TASK_CONTINUITY_BONUS, 1.0)
            logger.debug(
                "任务连续性加成: %s 置信度 %.2f -> %.2f",
                intent_value, confidence, boosted,
            )
            confidence = boosted

        # 对话连续性：如果上一轮意图与当前分类结果一致
        elif last_intent and intent_value == last_intent:
            boosted = min(confidence + CONTEXT_CONTINUITY_BONUS, 1.0)
            logger.debug(
                "对话连续性加成: %s 置信度 %.2f -> %.2f",
                intent_value, confidence, boosted,
            )
            confidence = boosted

        result["confidence"] = confidence
        return result
