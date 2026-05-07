"""FAQ 检索 - 退改政策、预订规则、旅游常识等"""

from __future__ import annotations

from ..llm.client import ChatMessage, get_llm_client

# 内置 FAQ 知识库
FAQ_DATABASE: dict[str, str] = {
    "退款政策": "订单未使用可申请退款。出行前72小时免费取消，72小时内收取10%手续费。已使用的订单不支持退款。",
    "退改规则": "酒店：入住前24小时免费取消；景区：游玩当天不可退；机票：按航空公司规定执行。",
    "预订规则": "预订时需提供真实姓名和证件信息。部分商品需要出行人信息。",
    "支付方式": "支持支付宝、微信支付、银联支付。",
    "会员积分": "消费1元=1积分，100积分可抵扣1元。积分不可转让。",
    "发票开具": "订单完成后可在订单详情页申请电子发票。",
    "客服电话": "如需人工帮助，请拨打客服热线 400-xxx-xxxx。",
    "旅游保险": "平台提供国内旅游意外险和境外旅游保险，建议出行前购买。保险可在下单时勾选，也可在订单详情中补购。保障内容包括意外伤害、医疗费用、航班延误等。",
    "行李规定": "国内航班经济舱一般可携带一件手提行李（不超过5kg）和一件托运行李（不超过20kg）。国际航班以航空公司规定为准。火车无行李重量硬性限制，但建议不超过20kg。",
    "签证信息": "国内出行无需签证。出境游请提前办理目的地国家签证，部分国家支持落地签或免签。建议出发前至少提前30天办理。",
    "儿童票": "景区：1.2米以下儿童免票，1.2-1.5米半价。机票：2-12岁儿童票一般为成人票价的50%。火车：1.2米以下免票，1.2-1.5米半价。",
    "退票手续费": "机票退票手续费因航空公司和舱位不同，一般为票价的5%-30%。火车票退票费：开车前48小时以上免费，24-48小时收取5%，24小时内收取10%。",
    "酒店入住": "入住时间一般为14:00后，退房时间为12:00前。入住时需出示预订人身份证件。部分酒店支持提前入住或延迟退房，需提前联系酒店确认。",
    "改签规则": "机票改签需在航班起飞前申请，费用根据航空公司规定。火车票可在开车前改签一次，不收取手续费。",
    "优惠券使用": "优惠券在结算页面自动匹配，每笔订单限用一张。部分优惠券有最低消费要求和有效期限制。",
}


class FAQRetriever:
    """FAQ 检索器 - 支持关键词匹配和 LLM 模糊匹配"""

    def __init__(self) -> None:
        self._keywords_index: dict[str, list[str]] = self._build_keyword_index()

    @staticmethod
    def _build_keyword_index() -> dict[str, list[str]]:
        """构建关键词到 FAQ 标题的映射，加速检索"""
        index: dict[str, list[str]] = {}
        # 额外的同义词/扩展关键词映射
        synonym_map: dict[str, list[str]] = {
            "退款": ["退款政策", "退票手续费"],
            "退票": ["退改规则", "退票手续费"],
            "取消": ["退改规则", "退款政策"],
            "改签": ["改签规则", "退改规则"],
            "保险": ["旅游保险"],
            "行李": ["行李规定"],
            "签证": ["签证信息"],
            "儿童": ["儿童票"],
            "小孩": ["儿童票"],
            "孩子": ["儿童票"],
            "入住": ["酒店入住"],
            "退房": ["酒店入住"],
            "积分": ["会员积分"],
            "发票": ["发票开具"],
            "开发票": ["发票开具"],
            "优惠": ["优惠券使用"],
            "优惠券": ["优惠券使用"],
            "折扣": ["优惠券使用"],
            "客服": ["客服电话"],
            "人工": ["客服电话"],
            "支付": ["支付方式"],
            "付款": ["支付方式"],
            "预订": ["预订规则"],
            "下单": ["预订规则"],
        }
        for keyword, faq_titles in synonym_map.items():
            index[keyword] = faq_titles
        return index

    async def search(self, query: str, top_k: int = 3) -> list[dict[str, str]]:
        """搜索 FAQ，返回最相关的条目列表

        Args:
            query: 用户查询
            top_k: 最多返回条目数

        Returns:
            list[dict]: [{"question": str, "answer": str}] 格式的列表
        """
        # 第一轮：精确关键词匹配
        matched_titles: set[str] = set()

        for keyword, answer in FAQ_DATABASE.items():
            if keyword in query:
                matched_titles.add(keyword)

        # 第二轮：扩展关键词匹配
        for keyword, titles in self._keywords_index.items():
            if keyword in query:
                matched_titles.update(titles)

        # 如果关键词匹配有结果，直接返回
        if matched_titles:
            results = []
            for title in list(matched_titles)[:top_k]:
                results.append({"question": title, "answer": FAQ_DATABASE[title]})
            return results

        # 第三轮：LLM 模糊匹配
        return await self._llm_match(query, top_k)

    async def _llm_match(self, query: str, top_k: int) -> list[dict[str, str]]:
        """使用 LLM 判断用户问题与 FAQ 的相关性"""
        faq_list = "\n".join(
            f"- {title}: {answer[:60]}..."
            for title, answer in FAQ_DATABASE.items()
        )

        prompt = f"""以下是我们的FAQ列表：
{faq_list}

用户问题: {query}

请判断用户问题与哪些FAQ最相关。
返回格式为JSON数组，每个元素包含 "question"(FAQ标题) 和 "relevance"(0-1的相关度)。
最多返回{top_k}条，如果没有相关的返回空数组 []。
只返回JSON，不要其他文字。"""

        messages = [
            ChatMessage(
                role="system",
                content="你是一个FAQ匹配助手，负责判断用户问题与FAQ条目的相关性。",
            ),
            ChatMessage(role="user", content=prompt),
        ]

        client = get_llm_client()
        try:
            resp = await client.chat_completion(
                messages,
                temperature=0.1,
                max_tokens=512,
                response_format={"type": "json_object"},
            )
            import json

            parsed = json.loads(resp.content)
            # 兼容 {"results": [...]} 或直接 [...]
            if isinstance(parsed, dict):
                items = parsed.get("results", parsed.get("items", []))
            elif isinstance(parsed, list):
                items = parsed
            else:
                return []

            results = []
            for item in items[:top_k]:
                question = item.get("question", "")
                if question in FAQ_DATABASE:
                    results.append(
                        {"question": question, "answer": FAQ_DATABASE[question]}
                    )
            return results
        except Exception:
            return []

    async def search_one(self, query: str) -> str | None:
        """兼容旧接口：返回单条最佳匹配答案"""
        results = await self.search(query, top_k=1)
        if results:
            return results[0]["answer"]
        return None
