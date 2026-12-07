import copy
import unittest
from datetime import date, timedelta

from studypilot import StudyAgent, Subject, AgentState

T = date(2026, 12, 7)


def make(**kw):
    st = AgentState(daily_hours=kw.get("hours", 4))
    st.subjects = [
        Subject("Hard-Soon", T + timedelta(days=3), difficulty=5, confidence=1.5, credits=4, target_hours=12),
        Subject("Easy-Late", T + timedelta(days=20), difficulty=1, confidence=4.5, credits=2, target_hours=6),
    ]
    return StudyAgent(st)


class AgentTests(unittest.TestCase):
    def test_prioritises_urgent_weak_subject(self):
        p = make().plan_day(T)
        self.assertEqual(p.sessions[0].subject, "Hard-Soon")

    def test_plan_uses_all_hours(self):
        p = make(hours=4).plan_day(T)
        self.assertAlmostEqual(sum(s.hours for s in p.sessions), 4.0)

    def test_expired_exam_ignored(self):
        a = make(); a.state.subjects.append(Subject("Past", T - timedelta(days=1)))
        self.assertNotIn("Past", [s.subject for s in a.plan_day(T).sessions])

    def test_learning_updates_confidence(self):
        a = make(); before = a.state.subjects[0].confidence
        a.log_session("Hard-Soon", 2, 5, T)
        self.assertGreater(a.state.subjects[0].confidence, before)
        self.assertEqual(a.state.subjects[0].studied_hours, 2)

    def test_missed_session_triggers_replan(self):
        a = make(); a.plan_day(T)           # plan issued, nothing logged
        p = a.plan_day(T + timedelta(days=1))
        self.assertTrue(any("Replanning" in n for n in p.notes))

    def test_infeasible_detected(self):
        a = make(hours=1)
        f = a.feasibility(T)
        self.assertFalse(f["feasible"])
        self.assertGreater(f["required_daily"], 1)

    def test_horizon_does_not_mutate_state(self):
        a = make(); snap = copy.deepcopy(a.state.to_dict())
        a.plan_horizon(T, 5)
        self.assertEqual(snap, a.state.to_dict())

    def test_bad_rating_rejected(self):
        with self.assertRaises(ValueError):
            make().log_session("Hard-Soon", 1, 9, T)

    def test_final_days_force_revision(self):
        p = make().plan_day(T + timedelta(days=2))
        self.assertEqual(p.sessions[0].kind, "revise")


if __name__ == "__main__":
    unittest.main()
