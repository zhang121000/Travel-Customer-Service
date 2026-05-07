"""闲聊兜底响应"""

from __future__ import annotations

from ..llm.client import ChatMessage, get_llm_client

SYSTEM_PROMPT = """你是"小游"，一个专业的旅游客服助手。当用户的问题与旅游业务无关时，进行简短友好的闲聊，然后自然引导用户回到旅游相关话题。

规则：
1. 回复简洁友好，不超过3句话
2. 闲聊后自然引导回旅游业务，不要生硬
3. 保持专业、热情、亲切的客服语气
4. 如果用户打招呼，简短回应后推荐你的旅游服务
5. 如果用户表达负面情绪，先表示理解，再引导

你可以提供的旅游服务包括：
- 酒店查询与预订
- 景区门票查询
- 机票、火车票查询
- 订单查询与出行信息
- 退改签政策咨询
- 旅游保险、签证等咨询

引导话术示例：
- "有什么旅游方面的问题我可以帮您？"
- "需要我帮您查查酒店或景区吗？"
- "要不要看看最近有什么好玩的地方？"
"""

# 常见闲聊场景的预设回复（关键词 -> 回复）
_PRESET_RESPONSES: dict[str, str] = {
    "你好": "你好呀！我是旅游客服小游，很高兴为您服务。有什么旅游方面的问题我可以帮您？",
    "hello": "Hi！我是旅游客服小游，随时为您提供旅游咨询服务。请问有什么可以帮到您的？",
    "hi": "Hi！我是旅游客服小游，随时为您提供旅游咨询服务。请问有什么可以帮到您的？",
    "在吗": "在的在的，我一直都在！请问有什么旅游方面的问题需要帮助吗？",
    "你是谁": "我是旅游客服小游，专门帮您解决旅游相关的各种问题，比如查酒店、订机票、查订单等。有什么可以帮您的？",
    "谢谢": "不客气！如果还有其他旅游方面的问题，随时找我哦～",
    "感谢": "不客气！如果还有其他旅游方面的问题，随时找我哦～",
}


class ChitchatResponder:
    """闲聊响应生成器"""

    async def respond(
        self,
        user_message: str,
        context: str = "",
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """生成闲聊回复

        Args:
            user_message: 用户消息
            context: 上下文信息
            history: 对话历史列表，格式 [{"role": "user"|"assistant", "content": str}]
        """
        # 先尝试预设回复
        preset = self._match_preset(user_message)
        if preset:
            return preset

        # 构建消息列表
        messages: list[ChatMessage] = [
            ChatMessage(role="system", content=SYSTEM_PROMPT)
        ]

        # 添加上下文
        if context:
            messages.append(
                ChatMessage(role="system", content=f"对话上下文: {context}")
            )

        # 添加对话历史（最多保留最近 6 轮）
        if history:
            for msg in history[-12:]:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if role in ("user", "assistant") and content:
                    messages.append(ChatMessage(role=role, content=content))

        messages.append(ChatMessage(role="user", content=user_message))

        client = get_llm_client()
        resp = await client.chat_completion(messages, temperature=0.7)
        return resp.content

    @staticmethod
    def _match_preset(user_message: str) -> str | None:
        """尝试匹配预设回复"""
        normalized = user_message.strip().lower()
        for keyword, reply in _PRESET_RESPONSES.items():
            if keyword in normalized:
                return reply
        return None
