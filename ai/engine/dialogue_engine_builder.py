from pathlib import Path

from ..engine.dialogue_engine import DialogueEngine, DialogueConfig
from ..planning.clarify import ClarifyResponder
from ..planning.validator import TurnPlanValidator
from ..task.actions.builder import build_action_runner
from ..task.commands.processor import CommandProcessor
from ..task.flow.executor import FlowExecutor
from ..task.flow.loader import FlowLoader
from ..task.handler import TaskHandler
from ..infrastructure.llm import llm
from ..chitchat.handler import ChitchatHandler
from ..chitchat.responder import ChitchatResponder
from ..knowledge.handler import KnowledgeHandler
from ..knowledge.intents import KNOWLEDGE_INTENTS
from ..knowledge.planner import KnowledgePlanner
from ..knowledge.provider import (
    FAQKnowledgeProvider,
    HotelDBProvider,
    ScenicDBProvider,
    OrderDBProvider,
    FlightDBProvider,
    TrainDBProvider,
    BusDBProvider,
    TransferDBProvider,
    UserScheduleDBProvider,
)
from ..knowledge.responder import KnowledgeResponder
from ..knowledge.context_builder import KnowledgeContextBuilder
from ..planning.planner import TurnPlanner

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_FLOW_CONFIG_DIR = _PROJECT_ROOT / "flow_config"
_FLOW_CONFIG_FILES = ("user_flows.yml", "system_flows.yml")


def build_dialogue_engine() -> DialogueEngine:
    config = DialogueConfig()
    flow_paths = [_FLOW_CONFIG_DIR / f for f in _FLOW_CONFIG_FILES]
    flows = FlowLoader().load_many(flow_paths)
    return DialogueEngine(
        flows=flows,
        knowledge_intents=KNOWLEDGE_INTENTS,
        turn_planner=TurnPlanner(llm=llm),
        task_handler=TaskHandler(
            flows=flows,
            command_processor=CommandProcessor(),
            flow_executor=FlowExecutor(max_steps=config.max_flow_steps),
            action_runner=build_action_runner(llm=llm, include_custom_actions=True),
            max_steps=config.max_flow_steps,
        ),
        knowledge_handler=KnowledgeHandler(
            responder=KnowledgeResponder(llm=llm),
            providers=[
                OrderDBProvider(),
                HotelDBProvider(),
                ScenicDBProvider(),
                FlightDBProvider(),
                TrainDBProvider(),
                BusDBProvider(),
                TransferDBProvider(),
                UserScheduleDBProvider(),
                FAQKnowledgeProvider(),
            ],
            planner=KnowledgePlanner(intents=KNOWLEDGE_INTENTS),
            context_builder=KnowledgeContextBuilder(),
        ),
        chitchat_handler=ChitchatHandler(
            responder=ChitchatResponder(llm=llm),
        ),
        clarify_responder=ClarifyResponder(llm=llm),
        turn_plan_validator=TurnPlanValidator(),
        config=config,
    )
