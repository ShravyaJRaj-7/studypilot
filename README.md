# StudyPilot – Adaptive Exam-Study Planner Agent

**Course:** BTAM531 – Artificial Intelligence | **Assessment:** CIA-3

StudyPilot is a software-based intelligent agent that solves a real student problem:
*"I have several exams, limited hours and uneven confidence – what should I study today?"*
It **perceives** the exam calendar and study history, **reasons** with a utility function,
**acts** by producing a daily plan, **learns** from feedback and **replans** when you miss sessions.

## Features
- Utility-based prioritisation (urgency + weakness + remaining work, weighted by credits)
- Spaced-repetition and final-revision logic (`learn` / `revise` / `practice`)
- Reactive replanning when planned sessions are missed
- Learning element: confidence updated from your 1–5 understanding rating
- Look-ahead simulation (7-day plan) and feasibility check (earliest-deadline-first)
- Explainable output ("Why the agent chose this")
- JSON persistence; **zero third-party dependencies** (Python 3.9+)

## Run
```bash
python main.py demo --today 2026-12-07   # scripted demonstration
python main.py                            # interactive menu (loads demo data first time)
python main.py plan                       # print today's plan
python -m unittest discover -s tests -v   # run the 9 unit tests
```

## Structure
```
studypilot/agent.py    # the agent: perceive / reason / act / learn
studypilot/models.py   # Subject, Session, DayPlan, AgentState
studypilot/storage.py  # JSON save/load
studypilot/cli.py      # command-line interface
tests/test_agent.py    # unit tests
data/demo.json         # sample exam data
screenshots/           # screenshots for the report
```

## How the utility score works
```
urgency  = min(1, 7 / days_left)
weakness = (6 - confidence)/5 * (0.5 + difficulty/10)
remain   = remaining_hours / target_hours
score    = (0.45*urgency + 0.30*weakness + 0.25*remain) * (0.7 + 0.3*credits/4)
```
Each 30-minute slot goes to the subject with the highest `score / (1 + 0.6 * slots_already_today)`,
so time is balanced instead of spent on a single subject.
