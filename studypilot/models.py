"""Data models (the agent's internal world-state)."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import date
from typing import Optional


def _d(s: Optional[str]) -> Optional[date]:
    return date.fromisoformat(s) if s else None


@dataclass
class Subject:
    name: str
    exam_date: date
    difficulty: int = 3          # 1 (easy) .. 5 (very hard)  - student's own rating
    confidence: float = 2.5      # 1 (clueless) .. 5 (exam-ready) - learned over time
    credits: int = 3             # course weight
    target_hours: float = 20.0   # total hours the student wants to invest
    studied_hours: float = 0.0
    last_studied: Optional[date] = None

    @property
    def remaining(self) -> float:
        return max(0.0, self.target_hours - self.studied_hours)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["exam_date"] = self.exam_date.isoformat()
        d["last_studied"] = self.last_studied.isoformat() if self.last_studied else None
        return d

    @staticmethod
    def from_dict(d: dict) -> "Subject":
        return Subject(
            name=d["name"], exam_date=date.fromisoformat(d["exam_date"]),
            difficulty=int(d.get("difficulty", 3)), confidence=float(d.get("confidence", 2.5)),
            credits=int(d.get("credits", 3)), target_hours=float(d.get("target_hours", 20)),
            studied_hours=float(d.get("studied_hours", 0)), last_studied=_d(d.get("last_studied")),
        )


@dataclass
class Session:
    subject: str
    hours: float
    kind: str      # learn | revise | practice
    reason: str


@dataclass
class DayPlan:
    day: date
    sessions: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    trace: list = field(default_factory=list)   # explanation of decisions


@dataclass
class AgentState:
    daily_hours: float = 4.0
    subjects: list = field(default_factory=list)
    log: list = field(default_factory=list)      # {"date","subject","hours","rating"}
    issued_plans: dict = field(default_factory=dict)  # iso-date -> {subject: hours}

    def to_dict(self) -> dict:
        return {"daily_hours": self.daily_hours,
                "subjects": [s.to_dict() for s in self.subjects],
                "log": self.log, "issued_plans": self.issued_plans}

    @staticmethod
    def from_dict(d: dict) -> "AgentState":
        return AgentState(daily_hours=float(d.get("daily_hours", 4)),
                          subjects=[Subject.from_dict(s) for s in d.get("subjects", [])],
                          log=d.get("log", []), issued_plans=d.get("issued_plans", {}))
