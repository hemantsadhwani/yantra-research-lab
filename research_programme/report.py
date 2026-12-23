"""The morning report: what the agent tried, why, and what waits for a person. Written by code."""

from __future__ import annotations

from research_programme import blocks
from research_programme.schemas import Idea, Lesson
from research_programme.store import History


def idea_line(idea: Idea, lesson: Lesson | None) -> str:
    """One idea: what, why, how likely, and what happened."""
    proposal = idea.proposal
    parts = [f"{idea.number}. {blocks.words(proposal)}"]
    if proposal.because:
        parts.append(f"Because of lessons {', '.join(map(str, proposal.because))}.")
    if proposal.probability is not None:
        parts.append(f"Chance given: {proposal.probability:.0%}.")
    if idea.chosen_by == "fallback":
        parts.append("Picked by code, because the chooser's answers were refused.")
    if lesson is None:
        parts.append("Not finished.")
    elif lesson.approved:
        parts.append("SURVIVED every test.")
    else:
        score = "no score" if lesson.score is None else f"score {lesson.score}, margin {lesson.margin}"
        parts.append(f"Rejected ({score}).")
    return " ".join(parts)


def morning_report(history: History) -> str:
    """The whole run as plain text."""
    goal = history.goal
    lessons = {lesson.number: lesson for lesson in history.lessons}
    spent = (f"Studies {len(history.studies)}/{goal.max_studies} | trials {history.trials}/{goal.max_trials} | "
             f"${history.usd:.4f}/${goal.max_usd:.2f}")
    lines = [f"Goal: {goal.text}  (signed by {goal.signed_by})", spent, ""]
    lines += [idea_line(idea, lessons.get(idea.number)) for idea in history.ideas]
    lines.append("")
    lines += [f"WAITING FOR A PERSON: study {study.number}" for study in history.waiting]
    lines += [f"Study {decision.number}: {decision.choice} by {decision.by}. {decision.reason}"
              for decision in history.decisions]
    if history.stop:
        lines.append(f"Stopped: {history.stop.reason}. A signed extension continues it.")
    return "\n".join(lines)
