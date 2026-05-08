from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class StaticLink:
    target: str


@dataclass(slots=True)
class ConditionalLink:
    condition: str
    then: str

    @property
    def target(self) -> str:
        return self.then


@dataclass(slots=True)
class FallbackLink:
    target: str


FlowStepLink = StaticLink | ConditionalLink | FallbackLink


def link_from_json(data: Any) -> "StaticLink | ConditionalLink | FallbackLink":
    if isinstance(data, str):
        return StaticLink(target=data)
    if isinstance(data, dict):
        if "if" in data and "then" in data:
            if "else" in data:
                return FallbackLink(target=str(data["else"]))
            return ConditionalLink(condition=str(data["if"]), then=str(data["then"]))
        if "then" in data:
            return StaticLink(target=str(data["then"]))
    return StaticLink(target=str(data))
