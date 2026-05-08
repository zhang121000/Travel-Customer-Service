import time
from dataclasses import dataclass
from enum import Enum
from typing import List

from loguru import logger

from ..domain.message import Message, MessageType, ProcessResult
from ..task.commands.models import Command, SetSlotsCommand
from ..task.flow.steps import CollectSlotStep
from ..task.flow.model import FlowsList
from ..task.handler import TaskHandler
from ..knowledge.intents import KnowledgeIntent
from ..planning.planner import TurnPlanner
from ..planning.clarify import ClarifyResponder
from ..chitchat.handler import ChitchatHandler
from ..knowledge.handler import KnowledgeHandler
from ..domain.contexts import CollectSystemContext
from ..domain.state import DialogueState, Turn
from ..planning.validator import TurnPlanValidator


class TrackType(str, Enum):
    TASK = "task"
    KNOWLEDGE = "knowledge"
    CHITCHAT = "chitchat"


@dataclass(slots=True)
class DialogueConfig:
    session_timeout_seconds: float = 60.0 * 60.0
    max_flow_steps: int = 1000


class DialogueEngine:

    def __init__(
            self,
            flows: FlowsList,
            knowledge_intents: list[KnowledgeIntent],
            turn_planner: TurnPlanner,
            task_handler: TaskHandler,
            knowledge_handler: KnowledgeHandler,
            chitchat_handler: ChitchatHandler,
            clarify_responder: ClarifyResponder,
            turn_plan_validator: TurnPlanValidator,
            config: DialogueConfig
    ) -> None:
        self.flows = flows
        self.knowledge_intents = knowledge_intents
        self.turn_planner = turn_planner
        self.task_handler = task_handler
        self.knowledge_handler = knowledge_handler
        self.chitchat_handler = chitchat_handler
        self.clarify_responder = clarify_responder
        self.turn_plan_validator = turn_plan_validator
        self.config = config

    async def process(self, message: Message, state: DialogueState) -> ProcessResult:
        started = time.perf_counter()
        self._prepare_session(state)
        turn = self._begin_turn(state, message)

        if message.type is MessageType.OBJECT:
            state.set_focused_object(message.object)

        intent: str | None = None
        if message.type is MessageType.TEXT:
            turn_plan = await self.turn_planner.predict(message, state, self.flows, self.knowledge_intents)
            validation = self.turn_plan_validator.validate(
                turn_plan, state=state, flows=self.flows, knowledge_intents=self.knowledge_intents,
            )
            if not validation.valid:
                logger.info(
                    "[dialogue] sender={} clarify reason={} target={}",
                    message.sender_id, validation.reason, validation.clarify_target,
                )
                return await self._finish_with_clarify(
                    message=message, state=state, turn=turn,
                    reason=validation.reason,
                    clarify_target=validation.clarify_target,
                    clarify_message=validation.clarify_message,
                )
            if validation.selected_track == "task":
                commands: List[Command] = list(turn_plan.task.commands if turn_plan.task is not None else [])
                track_type = TrackType.TASK
                logger.info("[dialogue] sender={} track=task commands={}", message.sender_id, [c.command for c in commands])
            elif validation.selected_track == "knowledge":
                commands = []
                track_type = TrackType.KNOWLEDGE
                intent = turn_plan.knowledge.intent if turn_plan.knowledge else None
                logger.info("[dialogue] sender={} track=knowledge intent={}", message.sender_id, intent)
            else:
                commands = []
                track_type = TrackType.CHITCHAT
                logger.info("[dialogue] sender={} track=chitchat", message.sender_id)
        else:
            object_clarify_message = self._render_object_clarify_message(
                message=message, state=state, flows=self.flows,
            )
            if object_clarify_message is not None:
                logger.info("[dialogue] sender={} track=clarify_object", message.sender_id)
                return await self._finish_with_clarify(
                    message=message, state=state, turn=turn,
                    reason="object_requires_intent",
                    clarify_target="target_flow",
                    clarify_message=object_clarify_message,
                )
            commands = self._resolve_object_commands(
                message=message, state=state, flows=self.flows,
            )
            track_type = TrackType.TASK

        if track_type is TrackType.TASK:
            await self.task_handler.handle(commands=commands, state=state, turn=turn)
        elif track_type is TrackType.KNOWLEDGE:
            state.pause_active_task()
            state.latest_action_name = intent
            turn.assistant_messages.extend(
                await self.knowledge_handler.handle(message=message, state=state, intent=intent)
            )
        else:
            state.pause_active_task()
            turn.assistant_messages.extend(await self.chitchat_handler.handle(message=message, state=state))

        committed_turn = state.commit_pending_turn()
        if committed_turn is None:
            raise ValueError("No pending turn available for commit.")

        elapsed = (time.perf_counter() - started) * 1000
        logger.info(
            "[dialogue] sender={} track={} intent={} ms={:.1f}",
            message.sender_id, track_type.value, intent, elapsed,
        )
        return ProcessResult(
            sender_id=message.sender_id,
            message_id=message.message_id,
            messages=list(turn.assistant_messages),
        )

    def _prepare_session(self, state: DialogueState) -> None:
        session = state.current_session()
        now = time.time()
        if session is None:
            state.start_session()
            return
        if session.is_closed():
            state.reset_runtime_state_for_new_session()
            state.start_session()
            return
        if now - session.last_activity_at > self.config.session_timeout_seconds:
            state.close_current_session()
            state.reset_runtime_state_for_new_session()
            state.start_session()

    @staticmethod
    def _begin_turn(state: DialogueState, message: Message) -> Turn:
        if state.pending_turn is not None:
            raise ValueError("Cannot start a new turn while another pending turn exists.")
        return state.begin_turn(message)

    async def _finish_with_clarify(
            self,
            *,
            message: Message,
            state: DialogueState,
            turn: Turn,
            reason: str | None,
            clarify_target: str | None,
            clarify_message: str | None,
    ) -> ProcessResult:
        messages = await self.clarify_responder.respond(
            message=message, state=state,
            reason=reason,
            clarify_target=clarify_target,
            fallback_message=clarify_message,
        )
        turn.assistant_messages.extend(messages)
        state.commit_pending_turn()
        return ProcessResult(
            sender_id=message.sender_id,
            message_id=message.message_id,
            messages=list(turn.assistant_messages),
        )

    def _resolve_object_commands(
            self,
            message: Message,
            state: DialogueState,
            flows: FlowsList,
    ) -> List[Command]:
        message_object = message.object
        if message_object is None:
            return []

        object_type = message_object.type.strip().lower()
        collect_slot_name = self._current_collect_slot_name(state=state, flows=flows)

        if object_type == "order":
            if collect_slot_name == "order_no":
                return [SetSlotsCommand(slots={"order_no": message_object.id})]
            return []

        if object_type == "product":
            return []

        return []

    def _render_object_clarify_message(
            self,
            message: Message,
            state: DialogueState,
            flows: FlowsList,
    ) -> str | None:
        if message.type is not MessageType.OBJECT:
            return None

        message_object = message.object
        if message_object is None:
            return None

        object_type = message_object.type.strip().lower()
        if object_type not in {"order", "product"}:
            return None

        collect_slot_name = self._current_collect_slot_name(state=state, flows=flows)
        if object_type == "order" and collect_slot_name == "order_no":
            return None

        if object_type == "order":
            return "我已经收到这个订单了。你想查订单状态、查行程，还是申请退款呢？"
        return "我已经收到这个商品了。你想了解它的信息吗？"

    @staticmethod
    def _current_collect_slot_name(
            state: DialogueState,
            flows: FlowsList,
    ) -> str | None:
        if isinstance(state.active_system_flow, CollectSystemContext):
            return state.active_system_flow.slot_name or None

        active_task = state.active_task
        if active_task is None:
            return None
        current_flow = flows.flow_by_id(active_task.flow_id)
        if current_flow is None:
            return None
        current_step = current_flow.step_by_id(active_task.step_id)
        if not isinstance(current_step, CollectSlotStep):
            return None
        return current_step.slot_name
