from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class KnowledgeIntent:
    id: str
    description: str
    provider_ids: list[str] = field(default_factory=list)
    requires_object: str | None = None


KNOWLEDGE_INTENTS: list[KnowledgeIntent] = [
    KnowledgeIntent(
        id="hotel_info",
        description="酒店/住宿信息咨询",
        provider_ids=["faq.default", "db.hotel"],
    ),
    KnowledgeIntent(
        id="scenic_info",
        description="景区/景点信息咨询",
        provider_ids=["faq.default", "db.scenic"],
    ),
    KnowledgeIntent(
        id="flight_info",
        description="航班/机票信息咨询",
        provider_ids=["faq.default", "db.flight"],
    ),
    KnowledgeIntent(
        id="train_info",
        description="火车票信息咨询",
        provider_ids=["faq.default", "db.train"],
    ),
    KnowledgeIntent(
        id="transport_info",
        description="综合出行交通咨询（航班+火车+汽车+接送）",
        provider_ids=["db.flight", "db.train", "db.bus", "db.transfer"],
    ),
    KnowledgeIntent(
        id="bus_info",
        description="汽车票/长途客运信息咨询",
        provider_ids=["faq.default", "db.bus"],
    ),
    KnowledgeIntent(
        id="transfer_info",
        description="接送机/接送站/包车服务信息咨询",
        provider_ids=["faq.default", "db.transfer"],
    ),
    KnowledgeIntent(
        id="schedule_info",
        description="用户行程日程查询（某天有什么安排）",
        provider_ids=["faq.default", "db.user_schedule"],
    ),
    KnowledgeIntent(
        id="order_info",
        description="订单信息咨询",
        provider_ids=["faq.default", "db.order"],
        requires_object="order",
    ),
    KnowledgeIntent(
        id="trip_info",
        description="出行行程咨询",
        provider_ids=["faq.default", "db.order"],
        requires_object="order",
    ),
    KnowledgeIntent(
        id="refund_policy",
        description="退款/退改政策咨询",
        provider_ids=["faq.default", "rag.default"],
    ),
    KnowledgeIntent(
        id="travel_policy",
        description="旅游出行政策咨询",
        provider_ids=["faq.default", "rag.default"],
    ),
    KnowledgeIntent(
        id="insurance_info",
        description="旅游保险咨询",
        provider_ids=["faq.default", "rag.default"],
    ),
    KnowledgeIntent(
        id="member_info",
        description="会员/积分咨询",
        provider_ids=["faq.default"],
    ),
    KnowledgeIntent(
        id="general_travel_info",
        description="旅游通用信息咨询",
        provider_ids=["faq.default", "rag.default"],
    ),
]
