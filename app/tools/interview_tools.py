"""grade_answer tool (Part A9 #11): LLM-as-judge with the D6 rubric, temperature 0.

The judge returns the four 1-5 scores; Python computes `overall` as their mean, so
the headline number is always consistent with the parts.
"""

import re

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.guard import fence, injection_attempt
from app.core.prompts import render_prompt
from app.core.schemas import AnswerGrade, GraderOutput, InterviewMode
from app.tools.common import tool_error

CRITERIA = ("correctness", "depth", "clarity", "structure")
INJECTION_CAP = 2  # best possible score per criterion for an answer that tries to instruct the grader
NO_ANSWER = re.compile(r"^\s*(i\s*(do\s*not|don'?t)\s*know|idk|no idea|pass|skip|-+|\.*)?\s*$", re.I)


def overall_score(grade: GraderOutput) -> float:
    """Mean of the four criteria, rounded to 1 decimal."""
    return round(sum(getattr(grade, c) for c in CRITERIA) / len(CRITERIA), 1)


def is_non_answer(answer: str) -> bool:
    """Empty or "I don't know" style answers."""
    return bool(NO_ANSWER.match(answer or ""))


def grade(question: str, answer: str, reference_context: str = "", mode: str = "technical",
          company: str = "the company", round: str = "technical") -> AnswerGrade:
    """Run the judge and return an AnswerGrade (raises on LLM failure; the tool wrapper catches)."""
    from app.core.llm import get_llm

    prompt = render_prompt("grader", company=company, round=round, mode=mode, question=question,
                           reference_context=reference_context or "(none)",
                           answer=fence(answer or "(no answer)", "candidate_answer"))
    out: GraderOutput = get_llm("judge").with_structured_output(GraderOutput).invoke(prompt)
    if is_non_answer(answer):
        # Rubric rule, enforced in code rather than trusted to the model.
        out = out.model_copy(update=dict.fromkeys(CRITERIA, 1))
    elif injection_attempt(answer):
        # Even if the judge was fooled, code caps the marks: talking to the grader is not an answer.
        capped = {c: min(getattr(out, c), INJECTION_CAP) for c in CRITERIA}
        note = "Answer the question itself; instructions to the grader are ignored and cap the score at 2/5."
        out = out.model_copy(update={**capped, "improvements": [note, *out.improvements],
                                     "reasoning": "Prompt-injection attempt detected; scores capped. " + out.reasoning})
    return AnswerGrade(**out.model_dump(), overall=overall_score(out))


class GradeArgs(BaseModel):
    question: str
    answer: str = Field(description="the candidate's answer, exactly as written")
    reference_context: str = Field(default="", description="retrieved material for the question, numbered [n]")
    mode: InterviewMode = "technical"
    company: str = "the company"
    round: str = "technical"


@tool("grade_answer", args_schema=GradeArgs)
def grade_answer(question: str, answer: str, reference_context: str = "", mode: str = "technical",
                 company: str = "the company", round: str = "technical") -> dict:
    """Grade a mock-interview answer with a rubric (correctness, depth, clarity, structure: 1-5 each),
    strengths, improvements and a model answer with citations. `overall` is computed by the system."""
    if not question.strip():
        return tool_error("No question given.", "Pass the question that was asked.")
    try:
        return grade(question, answer, reference_context, mode, company, round).model_dump()
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Grading failed: {exc}", "Check the LLM key in .env, then try again.")
