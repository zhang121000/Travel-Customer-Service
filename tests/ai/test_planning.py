"""Tests for turn planning, validation, and command parsing."""

import json

import pytest

from ai.planning.plan import (
    TurnPlan, TaskTurnPlan, KnowledgeTurnPlan, ChitchatTurnPlan,
    TurnPlanValidationResult,
)
from ai.planning.parser import TurnPlanParser
from ai.task.commands.models import (
    StartFlowCommand, SetSlotsCommand, CancelFlowCommand, ResumeTaskCommand,
    parse_command,
)


class TestCommandParsing:
    def test_parse_start_flow(self):
        cmd = parse_command({"command": "start_flow", "flow": "order_query"})
        assert isinstance(cmd, StartFlowCommand)
        assert cmd.flow == "order_query"

    def test_parse_set_slots(self):
        cmd = parse_command({"command": "set_slots", "slots": {"order_no": "ORD123"}})
        assert isinstance(cmd, SetSlotsCommand)
        assert cmd.slots == {"order_no": "ORD123"}

    def test_parse_cancel_flow(self):
        cmd = parse_command({"command": "cancel_flow"})
        assert isinstance(cmd, CancelFlowCommand)

    def test_parse_resume_task(self):
        cmd = parse_command({"command": "resume_task", "flow": "order_query"})
        assert isinstance(cmd, ResumeTaskCommand)
        assert cmd.flow == "order_query"

    def test_parse_resume_task_no_flow(self):
        cmd = parse_command({"command": "resume_task"})
        assert isinstance(cmd, ResumeTaskCommand)
        assert cmd.flow is None


class TestTurnPlanParser:
    def test_parse_task_plan(self):
        llm_output = json.dumps({
            "task": {"commands": [{"command": "start_flow", "flow": "order_query"}]},
        })
        plan = TurnPlanParser().parse(llm_output)
        assert plan.task is not None
        assert len(plan.task.commands) == 1
        assert plan.knowledge is None
        assert plan.chitchat is None

    def test_parse_knowledge_plan(self):
        llm_output = json.dumps({
            "knowledge": {"intent": "hotel_info"},
        })
        plan = TurnPlanParser().parse(llm_output)
        assert plan.knowledge is not None
        assert plan.knowledge.intent == "hotel_info"
        assert plan.task is None

    def test_parse_chitchat_plan(self):
        llm_output = json.dumps({"chitchat": {}})
        plan = TurnPlanParser().parse(llm_output)
        assert plan.chitchat is not None
        assert plan.task is None
        assert plan.knowledge is None

    def test_parse_empty(self):
        plan = TurnPlanParser().parse("{}")
        assert plan.task is None
        assert plan.knowledge is None
        assert plan.chitchat is None

    def test_active_tracks(self):
        plan = TurnPlan(task=TaskTurnPlan(commands=[StartFlowCommand(flow="order_query")]))
        tracks = plan.active_tracks()
        assert "task" in tracks
        assert len(tracks) == 1
