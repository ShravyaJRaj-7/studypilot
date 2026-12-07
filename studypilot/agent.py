"""
StudyPilot agent core.

Agent type : goal-based + utility-based, with a learning element.
Environment: a student's exam calendar, available hours and study history
             (partially observable, dynamic, sequential).
Cycle      : PERCEIVE -> REASON (utility scoring) -> ACT (plan) -> LEARN (feedback)
Goal       : maximise exam readiness across all subjects before their exam dates.
"""
from __future__ import annotations
import copy
from datetime import date, timedelta
from typing import Optional

from .models import AgentState, DayPlan, Session, Subject

SLOT = 0.5                 # planning granularity (hours)
W_URGENCY, W_WEAK, W_REMAIN = 0.45, 0.30, 0.25   # utility weights
DIMINISH = 0.6             # penalty for stacking slots of same subject in a day
REVISION_GAP_DAYS = 3      # spaced-repetition trigger
CATCHUP_BONUS = 0.15       # boost per missed hour (reactive replanning)
LEARN_RATE = 0.4           # how fast confidence follows feedback


class StudyAgent:
    def __init__(self, state: Optional[AgentState] = None):
        self.state = state or AgentState()

    # ------------------------------------------------------------------ PERCEIVE
    def active_subjects(self, today: date) -> list[Subject]:
        return [s for s in self.state.subjects if s.exam_date > today]

    def days_left(self, s: Subject, today: date) -> int:
        return max(1, (s.exam_date - today).days)

    def missed_hours(self, today: date) -> dict:
        """Compare yesterday's issued plan with what was actually logged."""
        y = (today - timedelta(days=1)).isoformat()
        plan = self.state.issued_plans.get(y)
        if not plan:
            return {}
        done: dict = {}
        for e in self.state.log:
            if e["date"] == y:
                done[e["subject"]] = done.get(e["subject"], 0) + e["hours"]
        return {n: round(h - done.get(n, 0), 2) for n, h in plan.items()
                if h - done.get(n, 0) > 0.01}

    # -------------------------------------------------------------------- REASON
    def utility(self, s: Subject, today: date, missed: Optional[dict] = None) -> float:
        urgency = min(1.0, 7.0 / self.days_left(s, today))        # saturates inside last week
        weakness = (6 - s.confidence) / 5 * (0.5 + s.difficulty / 10)
        remain = s.remaining / s.target_hours if s.target_hours else 0
        score = W_URGENCY * urgency + W_WEAK * weakness + W_REMAIN * remain
        score *= 0.7 + 0.3 * (s.credits / 4)                       # weight by credits
        if missed and s.name in missed:
            score += CATCHUP_BONUS * missed[s.name]
        if s.remaining <= 0:
            score *= 0.2          # target met: only light revision
        return score

    def _kind(self, s: Subject, today: date) -> tuple[str, str]:
        dl = self.days_left(s, today)
        gap = (today - s.last_studied).days if s.last_studied else None
        if dl <= 2:
            return "revise", f"exam in {dl} day(s): final revision"
        if gap is not None and gap >= REVISION_GAP_DAYS and s.studied_hours > 0:
            return "revise", f"not touched for {gap} days: spaced revision"
        if s.confidence >= 4 or s.studied_hours >= 0.7 * s.target_hours:
            return "practice", "strong base: past papers / mock test"
        return "learn", "confidence is low: learn new material"

    # ----------------------------------------------------------------------- ACT
    def plan_day(self, today: date, hours: Optional[float] = None, record: bool = True) -> DayPlan:
        hours = self.state.daily_hours if hours is None else hours
        plan = DayPlan(day=today)
        subs = self.active_subjects(today)
        if not subs:
            plan.notes.append("No upcoming exams. Add a subject to get a plan.")
            return plan
        missed = self.missed_hours(today)
        if missed:
            plan.notes.append("Replanning: missed yesterday -> " +
                              ", ".join(f"{n} ({h}h)" for n, h in missed.items()))
        alloc = {s.name: 0.0 for s in subs}
        remaining_cap = {s.name: s.remaining + 1.0 for s in subs}   # allow a little extra
        for _ in range(int(hours / SLOT)):
            best, best_val = None, -1.0
            for s in subs:
                if remaining_cap[s.name] < SLOT and s.remaining > 0:
                    continue
                n_slots = alloc[s.name] / SLOT
                val = self.utility(s, today, missed) / (1 + DIMINISH * n_slots)
                if val > best_val:
                    best, best_val = s, val
            if best is None:
                break
            alloc[best.name] += SLOT
            remaining_cap[best.name] -= SLOT
        for s in sorted(subs, key=lambda x: -alloc[x.name]):
            h = alloc[s.name]
            if h <= 0:
                continue
            kind, why = self._kind(s, today)
            u = self.utility(s, today, missed)
            plan.sessions.append(Session(s.name, h, kind, why))
            plan.trace.append(f"{s.name}: utility={u:.2f}, exam in {self.days_left(s, today)}d, "
                              f"confidence {s.confidence:.1f}/5, remaining {s.remaining:.1f}h -> {h}h")
        if hours >= 3:
            plan.notes.append("Take a 10-minute break after every 90 minutes.")
        fe = self.feasibility(today)
        if not fe["feasible"]:
            plan.notes.append(f"WARNING: workload exceeds capacity. Need ~{fe['required_daily']:.1f}h/day "
                              f"(you have {self.state.daily_hours}h).")
        if record:
            self.state.issued_plans[today.isoformat()] = {x.subject: x.hours for x in plan.sessions}
        return plan

    def plan_horizon(self, start: date, days: int = 7) -> list[DayPlan]:
        """Look-ahead: simulate that every planned session is completed as advised."""
        sim = StudyAgent(copy.deepcopy(self.state))
        out = []
        for i in range(days):
            d = start + timedelta(days=i)
            p = sim.plan_day(d, record=False)
            out.append(p)
            for ses in p.sessions:
                sub = next(x for x in sim.state.subjects if x.name == ses.subject)
                sub.studied_hours += ses.hours
                sub.last_studied = d
                sim.state.log.append({"date": d.isoformat(), "subject": ses.subject,
                                      "hours": ses.hours, "rating": 3})
        return out

    def feasibility(self, today: date) -> dict:
        """Earliest-deadline-first capacity check."""
        subs = sorted(self.active_subjects(today), key=lambda s: s.exam_date)
        cum, worst, issues = 0.0, 0.0, []
        for s in subs:
            cum += s.remaining
            days = max(1, (s.exam_date - today).days)
            need = cum / days
            worst = max(worst, need)
            if need > self.state.daily_hours:
                issues.append(f"By {s.name} ({s.exam_date}): {cum:.1f}h needed in {days} days")
        return {"feasible": worst <= self.state.daily_hours,
                "required_daily": worst, "issues": issues}

    # --------------------------------------------------------------------- LEARN
    def log_session(self, subject: str, hours: float, rating: int, today: date) -> str:
        s = next((x for x in self.state.subjects if x.name.lower() == subject.lower()), None)
        if s is None:
            raise ValueError(f"Unknown subject: {subject}")
        if not 1 <= rating <= 5:
            raise ValueError("rating must be 1..5")
        old = s.confidence
        s.studied_hours += hours
        s.last_studied = today
        s.confidence = round((1 - LEARN_RATE) * s.confidence + LEARN_RATE * rating, 2)
        self.state.log.append({"date": today.isoformat(), "subject": s.name,
                               "hours": hours, "rating": rating})
        msg = f"Logged {hours}h of {s.name}. Confidence {old:.1f} -> {s.confidence:.1f}."
        if rating <= 2 and s.remaining < 3:
            s.target_hours += 3
            msg += " Understanding was poor, so I added 3h to the target."
        return msg
