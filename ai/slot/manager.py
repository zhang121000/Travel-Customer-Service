"""槽位管理器 - 管理各任务流程的槽位 schema 和验证"""

from __future__ import annotations

import re
from enum import Enum


class TaskType(str, Enum):
    ORDER_QUERY = "order_query"
    TRIP_QUERY = "trip_query"
    REFUND_APPLY = "refund_apply"
    COMPLAINT = "complaint"


# 各任务流程的必需槽位和可选槽位定义
TASK_SLOT_SCHEMAS: dict[TaskType, dict] = {
    TaskType.ORDER_QUERY: {
        "required": ["order_no"],
        "optional": [],
        "prompts": {
            "order_no": "请问您要查询哪个订单？请提供订单号。",
        },
    },
    TaskType.TRIP_QUERY: {
        "required": ["order_no"],
        "optional": ["travel_date"],
        "prompts": {
            "order_no": "请问您要查询哪个订单的出行信息？请提供订单号。",
        },
    },
    TaskType.REFUND_APPLY: {
        "required": ["order_no", "reason"],
        "optional": ["refund_amount", "product_name"],
        "prompts": {
            "order_no": "请问您要退哪个订单？请提供订单号。",
            "reason": "请问退款原因是什么？",
        },
    },
    TaskType.COMPLAINT: {
        "required": ["ticket_type", "description"],
        "optional": ["order_no"],
        "prompts": {
            "ticket_type": "请问您要提交什么类型的工单？（如：服务质量、商品问题、其他）",
            "description": "请描述您遇到的问题。",
        },
    },
}

# 工单类型合法枚举值
VALID_TICKET_TYPES = {"服务质量", "商品问题", "退改问题", "安全问题", "其他"}

# 订单号正则：ORD 开头 + 至少 8 位字母数字
_ORDER_NO_PATTERN = re.compile(r"^ORD[A-Za-z0-9]{8,}$")


class SlotManager:
    """槽位管理器"""

    def __init__(self) -> None:
        self._schemas = TASK_SLOT_SCHEMAS

    def get_missing_slots(self, task_type: str, current_slots: dict) -> list[str]:
        """获取缺失的必需槽位"""
        schema = self._schemas.get(TaskType(task_type))
        if schema is None:
            return []
        return [
            s for s in schema["required"]
            if s not in current_slots or not current_slots[s]
        ]

    def get_prompt_for_slot(self, task_type: str, slot_name: str) -> str:
        """获取槽位的追问提示"""
        schema = self._schemas.get(TaskType(task_type))
        if schema is None:
            return ""
        return schema["prompts"].get(slot_name, "")

    def validate_slot(self, task_type: str, slot_name: str, value: str) -> bool:
        """
        验证槽位值是否合法

        Args:
            task_type: 任务类型
            slot_name: 槽位名称
            value: 槽位值

        Returns:
            bool: 是否合法
        """
        if not value or not str(value).strip():
            return False

        value = str(value).strip()

        if slot_name == "order_no":
            return self._validate_order_no(value)
        elif slot_name == "refund_amount":
            return self._validate_refund_amount(value)
        elif slot_name == "reason":
            return self._validate_reason(value)
        elif slot_name == "ticket_type":
            return self._validate_ticket_type(value)
        elif slot_name == "description":
            return self._validate_description(value)
        elif slot_name == "travel_date":
            return self._validate_travel_date(value)

        # 未知槽位类型，默认非空即合法
        return bool(value)

    def confirm_slot(self, slots: dict, slot_name: str) -> dict:
        """
        将指定槽位标记为 confirmed

        Args:
            slots: 当前槽位字典
            slot_name: 要确认的槽位名

        Returns:
            dict: 更新后的槽位字典
        """
        if slot_name in slots:
            slots[f"{slot_name}_status"] = "confirmed"
        return slots

    def confirm_all_slots(self, slots: dict) -> dict:
        """
        将所有已有槽位标记为 confirmed

        Args:
            slots: 当前槽位字典

        Returns:
            dict: 更新后的槽位字典
        """
        for name in list(slots.keys()):
            if not name.endswith("_status") and slots[name]:
                slots[f"{name}_status"] = "confirmed"
        return slots

    def is_slot_confirmed(self, slots: dict, slot_name: str) -> bool:
        """检查槽位是否已确认"""
        return slots.get(f"{slot_name}_status") == "confirmed"

    def is_task_complete(self, task_type: str, current_slots: dict) -> bool:
        """检查任务的所有必需槽位是否已填满"""
        return len(self.get_missing_slots(task_type, current_slots)) == 0

    # ---- 内部校验方法 ----

    @staticmethod
    def _validate_order_no(value: str) -> bool:
        """订单号校验：ORD 开头 + 至少 8 位字母数字"""
        return bool(_ORDER_NO_PATTERN.match(value))

    @staticmethod
    def _validate_refund_amount(value: str) -> bool:
        """退款金额校验：正数"""
        try:
            amount = float(value)
            return amount > 0
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _validate_reason(value: str) -> bool:
        """退款原因校验：非空字符串，至少 2 个字符"""
        return len(value) >= 2

    @staticmethod
    def _validate_ticket_type(value: str) -> bool:
        """工单类型校验：必须在合法枚举中"""
        return value in VALID_TICKET_TYPES

    @staticmethod
    def _validate_description(value: str) -> bool:
        """问题描述校验：非空，至少 5 个字符"""
        return len(value) >= 5

    @staticmethod
    def _validate_travel_date(value: str) -> bool:
        """出行日期校验：非空即可（由 LLM 提取原文）"""
        return bool(value and value.strip())
