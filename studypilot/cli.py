"""Command-line interface for StudyPilot."""
import argparse
import os
import shutil
from datetime import date, timedelta

from . import storage
from .agent import StudyAgent
from .models import Subject

DATA = os.path.join("data", "state.json")
DEMO = os.path.join("data", "demo.json")


def fmt_plan(p) -> str:
    lines = [f"\n=== Plan for {p.day:%A, %d %b %Y} ==="]
    if not p.sessions:
        lines.append("  (nothing to schedule)")
    for s in p.sessions:
        lines.append(f"  {s.hours:>4.1f}h  {s.subject:<26} [{s.kind}]  - {s.reason}")
    for n in p.notes:
        lines.append(f"  * {n}")
    return "\n".join(lines)


def show_why(p) -> str:
    return "\nWhy the agent chose this:\n" + "\n".join(f"  - {t}" for t in p.trace)


def fmt_subjects(agent, today) -> str:
    rows = ["\n{:<26}{:<12}{:>5}{:>6}{:>10}{:>10}".format(
        "Subject", "Exam", "Days", "Conf", "Studied", "Left")]
    for s in sorted(agent.state.subjects, key=lambda x: x.exam_date):
        rows.append("{:<26}{:<12}{:>5}{:>6.1f}{:>9.1f}h{:>9.1f}h".format(
            s.name, str(s.exam_date), (s.exam_date - today).days, s.confidence,
            s.studied_hours, s.remaining))
    return "\n".join(rows)


def fmt_feasibility(agent, today) -> str:
    f = agent.feasibility(today)
    if f["feasible"]:
        return f"\nFeasible: your {agent.state.daily_hours}h/day is enough (need ~{f['required_daily']:.1f}h/day)."
    return ("\nNOT feasible at your current pace. Need ~%.1fh/day.\n" % f["required_daily"]
            + "\n".join("  - " + i for i in f["issues"]))


def interactive(agent, today, path):
    menu = ("\n--- StudyPilot ---\n1 Today's plan   2 7-day plan   3 Log a session   4 Subjects\n"
            "5 Add subject   6 Feasibility check   7 Set daily hours   8 Load demo   0 Exit\n> ")
    while True:
        c = input(menu).strip()
        try:
            if c == "1":
                p = agent.plan_day(today); print(fmt_plan(p), show_why(p))
            elif c == "2":
                for p in agent.plan_horizon(today, 7): print(fmt_plan(p))
            elif c == "3":
                n = input("Subject: "); h = float(input("Hours studied: "))
                r = int(input("How well did you understand (1-5)? "))
                print(agent.log_session(n, h, r, today))
            elif c == "4":
                print(fmt_subjects(agent, today))
            elif c == "5":
                agent.state.subjects.append(Subject(
                    name=input("Name: "), exam_date=date.fromisoformat(input("Exam date (YYYY-MM-DD): ")),
                    difficulty=int(input("Difficulty 1-5: ")), confidence=float(input("Confidence 1-5: ")),
                    credits=int(input("Credits: ")), target_hours=float(input("Target hours: "))))
            elif c == "6":
                print(fmt_feasibility(agent, today))
            elif c == "7":
                agent.state.daily_hours = float(input("Hours per day: "))
            elif c == "8":
                shutil.copy(DEMO, path); agent.state = storage.load(path); print("Demo loaded.")
            elif c == "0":
                break
        except (ValueError, KeyboardInterrupt) as e:
            print("Input error:", e)
        storage.save(agent.state, path)


def demo(today):
    """Scripted run that shows perceive -> plan -> act -> learn -> replan."""
    agent = StudyAgent(storage.load(DEMO))
    print(fmt_subjects(agent, today)); print(fmt_feasibility(agent, today))
    p = agent.plan_day(today); print(fmt_plan(p), show_why(p))
    print("\n[Student studies; rates understanding]")
    print(" ", agent.log_session("Artificial Intelligence", 2, 4, today))
    print(" ", agent.log_session("Machine Learning", 1, 2, today))
    print("  (Database Systems and Business Analytics were skipped)")
    tomorrow = today + timedelta(days=1)
    print("\n[Next day: agent perceives missed work and REPLANS]")
    p2 = agent.plan_day(tomorrow); print(fmt_plan(p2), show_why(p2))
    print("\n[Look-ahead for the rest of the week]")
    for p in agent.plan_horizon(tomorrow + timedelta(days=1), 3): print(fmt_plan(p))


def main(argv=None):
    ap = argparse.ArgumentParser(description="StudyPilot - adaptive study-planning agent")
    ap.add_argument("command", nargs="?", default="run", choices=["run", "demo", "plan"])
    ap.add_argument("--today", default=None, help="override date, YYYY-MM-DD")
    ap.add_argument("--data", default=DATA)
    a = ap.parse_args(argv)
    today = date.fromisoformat(a.today) if a.today else date.today()
    if a.command == "demo":
        return demo(today)
    agent = StudyAgent(storage.load(a.data))
    if not agent.state.subjects and os.path.exists(DEMO):
        print("No data found - loading demo data (edit via menu).")
        shutil.copy(DEMO, a.data); agent.state = storage.load(a.data)
    if a.command == "plan":
        p = agent.plan_day(today); print(fmt_plan(p), show_why(p)); storage.save(agent.state, a.data)
    else:
        interactive(agent, today, a.data)
