import json
import logging

from .plan import TaskTurnPlan, KnowledgeTurnPlan, ChitchatTurnPlan, TurnPlan
from ..task.commands.models import parse_command

logger = logging.getLogger(__name__)


class TurnPlanParser:
    def parse(self, llm_output: str) -> TurnPlan:
        llm_output = (llm_output or "").strip()
        # Strip markdown code fences that some models insist on wrapping JSON in
        if llm_output.startswith("```"):
            llm_output = llm_output.lstrip("`")
            if llm_output.lower().startswith("json"):
                llm_output = llm_output[4:]
            llm_output = llm_output.rstrip("`").strip()
        try:
            data = json.loads(llm_output)
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM turn plan output as JSON: %s", llm_output[:200])
            return TurnPlan()

        task_plan = None
        knowledge_plan = None
        chitchat_plan = None

        raw_task = data.get("task")
        if isinstance(raw_task, dict) and raw_task is not None:
            commands_data = raw_task.get("commands")
            try:
                commands = [parse_command(cmd) for cmd in (commands_data or []) if isinstance(cmd, dict)]
                task_plan = TaskTurnPlan(commands=commands)
            except Exception:
                task_plan = None

        raw_knowledge = data.get("knowledge")
        if isinstance(raw_knowledge, dict) and raw_knowledge is not None:
            intent = str(raw_knowledge.get("intent", "")).strip()
            if intent:
                knowledge_plan = KnowledgeTurnPlan(intent=intent)

        raw_chitchat = data.get("chitchat")
        if raw_chitchat is not None:
            chitchat_plan = ChitchatTurnPlan()

        return TurnPlan(
            task=task_plan,
            knowledge=knowledge_plan,
            chitchat=chitchat_plan,
        )
