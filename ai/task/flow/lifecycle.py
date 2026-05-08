from ...domain.state import DialogueState
from .model import FlowsList


def end_current_flow(state: DialogueState, flows: FlowsList) -> None:
    from ...domain.contexts import CompletedSystemContext
    if isinstance(state.active_system_flow, CompletedSystemContext):
        state.cancel_active_task()
        return
    if state.active_system_flow is not None:
        state.end_system_flow()
        return
    state.cancel_active_task()
    system_flow = flows.flow_by_id("system_completed")
    if system_flow is not None:
        start_step = system_flow.start_step()
        if start_step is not None:
            state.activate_system_flow(
                CompletedSystemContext(step_id=start_step.id)
            )
