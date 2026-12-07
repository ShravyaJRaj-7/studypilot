"""JSON persistence so the agent remembers between runs."""
import json
import os
from .models import AgentState


def load(path: str) -> AgentState:
    if not os.path.exists(path):
        return AgentState()
    with open(path, "r", encoding="utf-8") as f:
        return AgentState.from_dict(json.load(f))


def save(state: AgentState, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state.to_dict(), f, indent=2)
