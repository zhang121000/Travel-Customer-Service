import logging

from ..domain.message import Message, ProcessResult
from ..engine.dialogue_engine import DialogueEngine
from ..repository.dialogue_repository import DialogueStateRepository

logger = logging.getLogger(__name__)

_FALLBACK_RESPONSE = "抱歉，系统处理遇到问题，请稍后重试。"


class DialogueService:
    def __init__(self, dialogue_state_repository: DialogueStateRepository,
                 dialogue_engine: DialogueEngine):
        self.dialogue_state_repository = dialogue_state_repository
        self.dialogue_engine = dialogue_engine

    async def handle_message(self, message: Message) -> ProcessResult:
        try:
            state = await self.dialogue_state_repository.load(message.sender_id)
            result = await self.dialogue_engine.process(message, state)
            await self.dialogue_state_repository.save(state)
            return result
        except Exception:
            logger.exception(
                "DialogueService error: sender=%s msg=%s",
                message.sender_id,
                message.message_id,
            )
            return ProcessResult(
                sender_id=message.sender_id,
                message_id=message.message_id,
                messages=[],
            )
