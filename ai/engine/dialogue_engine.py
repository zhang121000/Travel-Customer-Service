"""对话引擎主逻辑 - 协调意图识别、槽位填充、知识检索、响应生成"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from app.database import async_execute, async_fetch_all, async_fetch_one

from ..chitchat.responder import ChitchatResponder
from ..clarify.responder import ClarifyResponder
from ..intent.classifier import IntentType
from ..intent.recognizer import IntentRecognizer
from ..knowledge.handler import KnowledgeHandler
from ..knowledge.refund import create_refund_request
from ..knowledge.ticket import create_ticket
from ..llm.client import ChatMessage, get_llm_client
from ..slot.extractor import SlotExtractor
from ..slot.manager import SlotManager
from ..utils import _now

logger = logging.getLogger(__name__)


def _fmt_dt(dt: Any) -> str:
    if dt is None:
        return ""
    return str(dt)


class DialogueEngine:
    """对话引擎 - 协调意图识别、槽位填充、知识检索、响应生成"""

    def __init__(self) -> None:
        self._recognizer = IntentRecognizer()
        self._extractor = SlotExtractor()
        self._slot_manager = SlotManager()
        self._knowledge = KnowledgeHandler()
        self._chitchat = ChitchatResponder()
        self._clarify = ClarifyResponder()

    # ---- 公开接口 ----

    async def handle_message(
        self,
        session_id: str,
        user_id: int,
        message: str,
    ) -> dict:
        """
        处理用户消息（非流式）

        Returns:
            dict: {"response": str, "intent": str | None, "slots": dict | None}
        """
        try:
            # 1. 确保会话存在
            await self._ensure_session(session_id, user_id, message)

            # 2. 保存用户消息
            await self._save_message(session_id, "user", message)

            # 3. 加载对话状态
            state = await self._load_state(session_id)
            current_task = state.get("current_task", "")
            slots: dict = state.get("slots") or {}
            pending_tasks: list = state.get("pending_tasks") or []

            # 4. 加载历史消息（用于上下文）
            history = await self._get_recent_history(session_id, limit=6)

            # 5. 意图识别
            dialogue_context = {
                "current_task": current_task,
                "last_intent": state.get("last_intent", ""),
                "history": history,
            }
            intent_result = await self._recognizer.recognize(message, dialogue_context)
            intent = intent_result["intent"]
            intent_value = intent.value if isinstance(intent, IntentType) else intent
            confidence = intent_result["confidence"]
            sub_intent = intent_result.get("sub_intent")

            logger.info(
                "会话 %s 意图识别: %s (置信度 %.2f, 子意图 %s)",
                session_id, intent_value, confidence, sub_intent,
            )

            # 6. 分支处理
            response_text = ""

            if intent_value == IntentType.CHITCHAT.value:
                # 闲聊兜底
                response_text = await self._chitchat.respond(
                    message, context="", history=history,
                )
                # 将当前任务压栈（用户已偏离业务，但保留任务状态以便恢复）
                if current_task:
                    pending_tasks.append({
                        "task": current_task,
                        "slots": slots.copy(),
                    })
                    logger.info("闲聊切换，任务压栈: %s, 栈深度: %d", current_task, len(pending_tasks))
                    current_task = ""
                    slots = {}

            elif intent_value == IntentType.CANCEL.value:
                # 取消当前任务
                if current_task:
                    logger.info("用户取消任务: %s, 清空槽位和任务栈", current_task)
                current_task = ""
                slots = {}
                pending_tasks = []
                response_text = "好的，已为您取消当前任务。请问还有什么可以帮您的吗？"

            elif intent_value in (
                IntentType.ORDER_QUERY.value,
                IntentType.TRIP_QUERY.value,
                IntentType.REFUND_APPLY.value,
                IntentType.COMPLAINT.value,
            ):
                # 业务意图：槽位填充 → 检查完整性 → 知识检索 → 响应生成
                response_text, current_task, slots, pending_tasks = await self._handle_business_intent(
                    session_id=session_id,
                    user_id=user_id,
                    intent=intent_value,
                    sub_intent=sub_intent,
                    message=message,
                    current_task=current_task,
                    slots=slots,
                    pending_tasks=pending_tasks,
                    history=history,
                )

            elif intent_value == IntentType.PRODUCT_QUERY.value:
                # 产品咨询：直接检索
                if sub_intent:
                    slots["sub_intent"] = sub_intent
                knowledge = await self._knowledge.handle(intent_value, slots)
                if knowledge:
                    response_text = await self._generate_knowledge_response(
                        message, intent_value, knowledge, history,
                    )
                else:
                    response_text = await self._clarify.respond(
                        message,
                        possible_intents=["酒店查询", "景区查询", "机票查询", "火车票查询"],
                        missing_info="请告诉我您想查询什么类型的产品，以及目的地。",
                    )
            else:
                # 兜底澄清
                response_text = await self._clarify.respond(message)

            # 7. 保存助手消息
            metadata = {
                "intent": intent_value,
                "confidence": confidence,
                "sub_intent": sub_intent,
                "slots": slots,
            }
            await self._save_message(session_id, "assistant", response_text, metadata)

            # 8. 保存对话状态
            await self._save_state(session_id, current_task, slots, intent_value, pending_tasks)

            return {
                "response": response_text,
                "intent": intent_value,
                "slots": slots if slots else None,
            }

        except Exception as e:
            logger.exception("处理消息异常: session=%s message=%s", session_id, message)
            error_response = "抱歉，系统处理遇到问题，请稍后重试。"
            # 尝试保存错误消息
            try:
                await self._save_message(session_id, "assistant", error_response)
            except Exception:
                pass
            return {
                "response": error_response,
                "intent": None,
                "slots": None,
            }

    async def handle_message_stream(
        self,
        session_id: str,
        user_id: int,
        message: str,
    ) -> AsyncGenerator[str, None]:
        """处理用户消息（流式）- 先完整处理再逐字输出"""
        result = await self.handle_message(session_id, user_id, message)
        text = result["response"]
        # 逐块输出（模拟流式）
        chunk_size = 4
        for i in range(0, len(text), chunk_size):
            yield text[i : i + chunk_size]

    async def list_sessions(self, user_id: int, page_no: int, page_size: int) -> dict:
        """获取用户的会话列表"""
        offset = (page_no - 1) * page_size
        rows = await async_fetch_all(
            """
            SELECT conversation_id, user_id, title, status_code, created_at, updated_at
            FROM conversations
            WHERE user_id = %s AND status_code = 'active'
            ORDER BY updated_at DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, page_size, offset),
        )
        total_row = await async_fetch_one(
            "SELECT COUNT(*) AS total FROM conversations WHERE user_id = %s AND status_code = 'active'",
            (user_id,),
        )
        return {
            "list": rows or [],
            "total": total_row["total"] if total_row else 0,
        }

    async def get_session(self, session_id: str) -> dict | None:
        """获取会话详情"""
        return await async_fetch_one(
            """
            SELECT conversation_id, user_id, title, status_code, created_at, updated_at
            FROM conversations WHERE conversation_id = %s
            """,
            (session_id,),
        )

    async def list_messages(self, session_id: str, page_no: int, page_size: int) -> dict:
        """获取会话历史消息"""
        offset = (page_no - 1) * page_size
        rows = await async_fetch_all(
            """
            SELECT id, conversation_id, role, content, metadata, created_at
            FROM messages
            WHERE conversation_id = %s
            ORDER BY created_at ASC
            LIMIT %s OFFSET %s
            """,
            (session_id, page_size, offset),
        )
        total_row = await async_fetch_one(
            "SELECT COUNT(*) AS total FROM messages WHERE conversation_id = %s",
            (session_id,),
        )
        # 解析 metadata JSON
        result = []
        for row in (rows or []):
            meta = row.get("metadata")
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except json.JSONDecodeError:
                    meta = None
            row["metadata"] = meta
            result.append(row)
        return {
            "list": result,
            "total": total_row["total"] if total_row else 0,
        }

    # ---- 内部方法 ----

    async def _ensure_session(self, session_id: str, user_id: int, first_message: str) -> None:
        """确保会话存在，不存在则创建（原子操作，避免并发竞态）"""
        now = _now()
        title = first_message[:50] if len(first_message) <= 50 else first_message[:47] + "..."
        await async_execute(
            """
            INSERT IGNORE INTO conversations (conversation_id, user_id, title, status_code, created_at, updated_at)
            VALUES (%s, %s, %s, 'active', %s, %s)
            """,
            (session_id, user_id, title, now, now),
        )

    async def _save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: dict | None = None,
    ) -> None:
        """保存消息到数据库"""
        now = _now()
        meta_json = json.dumps(metadata, ensure_ascii=False) if metadata else None
        await async_execute(
            """
            INSERT INTO messages (conversation_id, role, content, metadata, created_at)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (session_id, role, content, meta_json, now),
        )
        # 更新会话的 updated_at
        await async_execute(
            "UPDATE conversations SET updated_at = %s WHERE conversation_id = %s",
            (now, session_id),
        )

    async def _load_state(self, session_id: str) -> dict:
        """加载对话状态"""
        row = await async_fetch_one(
            """
            SELECT current_task, last_intent, slots, pending_tasks
            FROM dialogue_states WHERE conversation_id = %s
            """,
            (session_id,),
        )
        if row is None:
            return {}
        slots = row.get("slots")
        if isinstance(slots, str):
            try:
                slots = json.loads(slots)
            except json.JSONDecodeError:
                slots = {}
        pending_tasks = row.get("pending_tasks")
        if isinstance(pending_tasks, str):
            try:
                pending_tasks = json.loads(pending_tasks)
            except json.JSONDecodeError:
                pending_tasks = []
        return {
            "current_task": row.get("current_task", ""),
            "slots": slots or {},
            "pending_tasks": pending_tasks or [],
            "last_intent": row.get("last_intent", ""),
        }

    async def _save_state(
        self,
        session_id: str,
        current_task: str,
        slots: dict,
        last_intent: str,
        pending_tasks: list | None = None,
    ) -> None:
        """保存对话状态（原子操作，使用 UPSERT 避免并发竞态）"""
        now = _now()
        slots_json = json.dumps(slots, ensure_ascii=False)
        pending_json = json.dumps(pending_tasks, ensure_ascii=False) if pending_tasks else None
        await async_execute(
            """
            INSERT INTO dialogue_states (conversation_id, current_task, last_intent, slots, pending_tasks, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                current_task = VALUES(current_task),
                last_intent = VALUES(last_intent),
                slots = VALUES(slots),
                pending_tasks = VALUES(pending_tasks),
                updated_at = VALUES(updated_at)
            """,
            (session_id, current_task, last_intent, slots_json, pending_json, now, now),
        )

    async def _get_recent_history(self, session_id: str, limit: int = 6) -> list[dict]:
        """获取最近的对话历史"""
        rows = await async_fetch_all(
            """
            SELECT role, content FROM messages
            WHERE conversation_id = %s
            ORDER BY created_at DESC LIMIT %s
            """,
            (session_id, limit),
        )
        if not rows:
            return []
        return list(reversed(rows))

    async def _handle_business_intent(
        self,
        session_id: str,
        user_id: int,
        intent: str,
        sub_intent: str | None,
        message: str,
        current_task: str,
        slots: dict,
        pending_tasks: list,
        history: list[dict],
    ) -> tuple[str, str, dict, list]:
        """处理业务意图，返回 (response, current_task, slots, pending_tasks)"""

        # 如果意图与当前任务不同，将当前任务压栈
        if current_task and intent != current_task:
            # 保存当前任务到栈中
            pending_tasks.append({
                "task": current_task,
                "slots": slots.copy(),
            })
            logger.info("任务压栈: %s, 栈深度: %d", current_task, len(pending_tasks))
            slots = {}
        current_task = intent

        # 槽位提取
        new_slots = await self._extractor.extract(message, intent, slots)
        if new_slots:
            for k, v in new_slots.items():
                if self._slot_manager.validate_slot(intent, k, v):
                    slots[k] = v

        # 如果是产品查询，补充子意图
        if sub_intent:
            slots["sub_intent"] = sub_intent

        # 检查槽位完整性
        missing = self._slot_manager.get_missing_slots(intent, slots)
        if missing:
            # 需要追问
            slot_to_ask = missing[0]
            prompt = self._slot_manager.get_prompt_for_slot(intent, slot_to_ask)
            if prompt:
                return prompt, current_task, slots, pending_tasks
            # 没有预设追问，用 LLM 生成
            response = await self._clarify.respond(
                message,
                missing_info=f"还需要以下信息: {', '.join(missing)}",
                missing_slots=missing,
            )
            return response, current_task, slots, pending_tasks

        # 槽位完整，根据意图执行具体业务
        if intent == IntentType.REFUND_APPLY.value:
            # 退款申请：写入 refund_requests 表
            result = await create_refund_request(
                user_id=user_id,
                order_no=slots.get("order_no", ""),
                reason=slots.get("reason", ""),
                requested_amount=float(slots["refund_amount"]) if slots.get("refund_amount") else None,
                product_name=slots.get("product_name"),
            )
            response = result["message"]
        elif intent == IntentType.COMPLAINT.value:
            # 工单提交：写入 tickets 表
            response = await self._create_ticket(user_id, slots)
        else:
            # 其他意图：知识检索
            knowledge = await self._knowledge.handle(intent, slots)
            if knowledge:
                response = await self._generate_knowledge_response(
                    message, intent, knowledge, history,
                )
            else:
                response = "抱歉，暂时无法查询到相关信息。请稍后重试或联系人工客服。"

        # 任务完成后，从栈中恢复上一个任务（如果有）
        if pending_tasks:
            prev = pending_tasks.pop()
            current_task = prev["task"]
            slots = prev["slots"]
            logger.info("任务弹栈: %s, 栈深度: %d", current_task, len(pending_tasks))
        else:
            current_task = ""
            slots = {}

        return response, current_task, slots, pending_tasks

    async def _generate_knowledge_response(
        self,
        user_message: str,
        intent: str,
        knowledge: dict,
        history: list[dict],
    ) -> str:
        """根据检索到的知识生成回复"""
        data_type = knowledge.get("type", "")
        data = knowledge.get("data")

        if data_type == "faq":
            # FAQ 直接返回答案
            if isinstance(data, list):
                answers = [item.get("answer", "") for item in data if item.get("answer")]
                return "\n".join(answers) if answers else "抱歉，暂无相关信息。"
            elif isinstance(data, str):
                return data
            return "抱歉，暂无相关信息。"

        # 业务数据，用 LLM 生成自然语言回复
        data_str = json.dumps(data, ensure_ascii=False, default=str)
        system_prompt = """你是一个专业的旅游客服助手。根据检索到的业务数据，生成自然、友好的回复。
规则：
1. 回复简洁明了，突出关键信息
2. 使用用户友好的语言，不要直接输出数据库字段
3. 如果是列表数据，适当格式化展示
4. 如果数据为空，告知用户未找到相关信息"""

        messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=f"用户问题: {user_message}\n\n检索到的数据:\n{data_str}"),
        ]
        client = get_llm_client()
        resp = await client.chat_completion(messages, temperature=0.3)
        return resp.content

    async def _create_ticket(self, user_id: int, slots: dict) -> str:
        """创建工单"""
        ticket_type = slots.get("ticket_type", "其他")
        description = slots.get("description", "")
        order_no = slots.get("order_no") or None

        result = await create_ticket(
            user_id=user_id,
            ticket_type=ticket_type,
            description=description,
            order_no=order_no,
        )
        return result["message"]


_engine: DialogueEngine | None = None


def get_dialogue_engine() -> DialogueEngine:
    global _engine
    if _engine is None:
        _engine = DialogueEngine()
    return _engine
