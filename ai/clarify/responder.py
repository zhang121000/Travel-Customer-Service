"""意图澄清响应"""

from __future__ import annotations

from ..llm.client import ChatMessage, get_llm_client

SYSTEM_PROMPT = """你是一个旅游客服助手。当用户的消息不够明确、匹配多个意图、或缺少关键信息时，
你需要生成一个友好的澄清回复，引导用户明确需求。

规则：
1. 简洁明了地说明你理解到的内容
2. 给出明确的选项让用户选择
3. 不超过3句话
4. 使用编号列表呈现选项，方便用户选择
5. 语气友好耐心，不要让用户觉得被质问
"""

# 常见模糊场景的预设回复（部分条目保留供未来扩展使用）
_PRESET_CLARIFICATIONS: dict[str, str] = {
    "empty_query": "您好，请问有什么可以帮您的？我可以帮您查询酒店、景区、机票、火车票，或者查询订单信息。",
    "greeting_with_intent": "您好！请问您想了解哪方面的信息呢？\n1. 酒店查询\n2. 景区门票\n3. 交通出行（机票/火车票）\n4. 订单查询",
    "product_type_ambiguous": "您是想查询哪类产品呢？\n1. 酒店住宿\n2. 景区门票\n3. 机票\n4. 火车票",
}


class ClarifyResponder:
    """澄清响应生成器"""

    async def respond(
        self,
        user_message: str,
        possible_intents: list[str] | None = None,
        missing_info: str = "",
        missing_slots: list[str] | None = None,
    ) -> str:
        """生成澄清回复

        Args:
            user_message: 用户输入的消息
            possible_intents: 可能匹配的意图列表
            missing_info: 缺少的信息描述
            missing_slots: 缺少的槽位名称列表
        """
        # 尝试预设回复
        if not user_message.strip():
            return _PRESET_CLARIFICATIONS["empty_query"]

        prompt_parts = [f"用户说: {user_message}"]
        if possible_intents:
            prompt_parts.append(f"可能的意图: {', '.join(possible_intents)}")
        if missing_info:
            prompt_parts.append(f"缺少的信息: {missing_info}")
        if missing_slots:
            slot_names = self._slot_display_names(missing_slots)
            prompt_parts.append(f"需要用户补充: {', '.join(slot_names)}")

        messages = [
            ChatMessage(role="system", content=SYSTEM_PROMPT),
            ChatMessage(role="user", content="\n".join(prompt_parts)),
        ]
        client = get_llm_client()
        resp = await client.chat_completion(messages, temperature=0.3, max_tokens=256)
        return resp.content

    async def respond_with_options(
        self,
        user_message: str,
        options: list[dict[str, str]],
    ) -> str:
        """生成带有结构化选项的澄清回复

        Args:
            user_message: 用户消息
            options: 选项列表，格式 [{"label": str, "description": str}]
        """
        if not options:
            return await self.respond(user_message)

        options_text = "\n".join(
            f"{i + 1}. {opt.get('label', '')} - {opt.get('description', '')}"
            for i, opt in enumerate(options)
        )

        prompt = f"""用户说: {user_message}

请根据以下选项生成一个友好的澄清回复，让用户选择：

{options_text}

要求：
1. 先简短说明你理解到的用户意图
2. 列出上述选项供用户选择
3. 不超过3句话"""

        messages = [
            ChatMessage(role="system", content=SYSTEM_PROMPT),
            ChatMessage(role="user", content=prompt),
        ]
        client = get_llm_client()
        resp = await client.chat_completion(messages, temperature=0.3, max_tokens=256)
        return resp.content

    @staticmethod
    def _slot_display_names(slot_names: list[str]) -> list[str]:
        """将槽位名称转为中文显示名"""
        display_map: dict[str, str] = {
            "order_no": "订单号",
            "travel_date": "出行日期",
            "reason": "退款原因",
            "refund_amount": "退款金额",
            "ticket_type": "工单类型",
            "description": "问题描述",
            "area": "目的地/地区",
            "departure": "出发地",
            "arrival": "到达地",
            "date": "日期",
            "product_type": "产品类型",
            "star": "酒店星级",
        }
        return [display_map.get(name, name) for name in slot_names]
