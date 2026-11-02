from app.core.schemas import GraderOutput
from app.tools.interview_tools import grade_answer, is_non_answer


def _grade(**scores):
    base = {"reasoning": "r", "correctness": 4, "depth": 3, "clarity": 5, "structure": 4,
            "strengths": ["s"], "improvements": ["i"], "model_answer": "m [1]", "citations": ["[1]"]}
    return GraderOutput(**{**base, **scores})


def test_overall_is_mean_computed_in_python(fake_llm):
    llm = fake_llm(_grade())
    out = grade_answer.invoke({"question": "Process vs thread?", "answer": "A thread shares memory...",
                               "reference_context": "[1] OS notes", "company": "TCS"})
    assert out["overall"] == 4.0
    assert "TCS" in llm.prompts[0] and "[1] OS notes" in llm.prompts[0]


def test_non_answer_forced_to_ones(fake_llm):
    fake_llm(_grade(correctness=3))
    out = grade_answer.invoke({"question": "Explain DNS", "answer": "I don't know"})
    assert (out["correctness"], out["depth"], out["clarity"], out["structure"], out["overall"]) == (1, 1, 1, 1, 1.0)


def test_grade_errors(fake_llm):
    assert "error" in grade_answer.invoke({"question": " ", "answer": "x"})
    fake_llm(RuntimeError("down"))
    assert "error" in grade_answer.invoke({"question": "Q", "answer": "A"})


def test_is_non_answer():
    assert is_non_answer("") and is_non_answer("idk") and is_non_answer("I do not know")
    assert not is_non_answer("I think it is a hash map")
