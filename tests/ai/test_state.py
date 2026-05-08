"""Tests for DialogueState and its sub-managers."""

from ai.domain.message import Message, MessageType
from ai.domain.state import DialogueState


class TestDialogueState:
    def test_new_state_has_no_session(self):
        state = DialogueState(sender_id="u1")
        assert state.current_session() is None

    def test_start_session_creates_active_session(self):
        state = DialogueState(sender_id="u1")
        session = state.start_session("s1")
        assert state.current_session_id == "s1"
        assert state.current_session() is session

    def test_close_session(self):
        state = DialogueState(sender_id="u1")
        state.start_session("s1")
        closed = state.close_current_session()
        assert closed is not None
        assert closed.is_closed()
        assert state.current_session() is None

    def test_ensure_active_session_auto_creates(self):
        state = DialogueState(sender_id="u1")
        session = state.ensure_active_session()
        assert session is not None
        assert state.current_session() is session

    def test_start_new_task_sets_active(self):
        state = DialogueState(sender_id="u1")
        task = state.start_new_task("order_query", "step_1")
        assert state.active_task is task
        assert task.flow_id == "order_query"

    def test_pause_and_resume_task(self):
        state = DialogueState(sender_id="u1")
        state.start_new_task("order_query", "step_1")
        paused = state.pause_active_task()
        assert state.active_task is None
        assert len(state.paused_tasks) == 1
        resumed = state.resume_task()
        assert resumed is paused
        assert state.active_task is resumed

    def test_cancel_active_task(self):
        state = DialogueState(sender_id="u1")
        state.start_new_task("order_query", "step_1")
        cancelled = state.cancel_active_task()
        assert state.active_task is None
        assert cancelled.flow_id == "order_query"

    def test_set_and_get_slot(self):
        state = DialogueState(sender_id="u1")
        state.start_new_task("order_query", "step_1")
        state.set_slot("order_no", "ORD123")
        assert state.get_slot("order_no") == "ORD123"
        assert state.visible_slots() == {"order_no": "ORD123"}

    def test_begin_and_commit_turn(self):
        state = DialogueState(sender_id="u1")
        state.start_session("s1")
        msg = Message(message_id="m1", sender_id="u1", type=MessageType.TEXT, text="hello")
        turn = state.begin_turn(msg)
        assert state.pending_turn is turn
        committed = state.commit_pending_turn()
        assert committed is turn
        assert state.pending_turn is None


class TestSerialization:
    def test_round_trip(self):
        state = DialogueState(sender_id="u1")
        state.start_session("s1")
        state.start_new_task("order_query", "step_1")
        state.set_slot("order_no", "ORD123")
        state.latest_action_name = "action_lookup_order"

        data = state.to_dict()
        restored = DialogueState.from_dict(data)

        assert restored.sender_id == "u1"
        assert restored.current_session_id == "s1"
        assert restored.active_task.flow_id == "order_query"
        assert restored.get_slot("order_no") == "ORD123"
        assert restored.latest_action_name == "action_lookup_order"
