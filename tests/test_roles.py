"""Role families and role-aware interview question picking."""

from types import SimpleNamespace

from app.core.roles import role_family, role_in_text, same_family
from app.graph.agents import interview_graph
from app.rag.retriever import RetrievedChunk


def test_role_family():
    assert role_family("Data Analyst Intern") == "data"
    assert role_family("SDE (Android)") == "mobile"
    assert role_family("Graduate Analyst") == "software"  # a bank's software role, not data
    assert role_family("") is None and role_family(None) is None


def test_same_family():
    assert not same_family("SDE (Android)", "Data Analyst")
    assert not same_family("SDE (Android)", "Software Engineer")
    assert same_family("Software Developer", "SDE-1")
    assert same_family("anything", None)  # no target role: keep everything


def test_role_in_text():
    assert role_in_text("mock interview for the Data Analyst role at CRED") == "Data Analyst"
    assert role_in_text("cred data analyst technical mock") == "data analyst"
    assert role_in_text("mock interview for CRED") is None


def _chunk(cid, company, role, round_, lines):
    meta = {"doc_type": "experience", "company": company, "role": role, "round": round_, "title": cid}
    return RetrievedChunk(chunk_id=cid, text="header\n" + "\n".join(f"- {line}" for line in lines), metadata=meta)


def test_gather_skips_other_role_and_borrows_same_role(monkeypatch):
    cred = _chunk("c1", "CRED", "SDE (Android)", "technical",
                  ["Explain the activity lifecycle in Android?", "About 30 minutes: Kotlin coroutines and Compose"])
    other = _chunk("o1", "Tiger", "Data Analyst", "technical",
                   ["Write a SQL query for the second highest salary?", "About 30 minutes: SQL joins, Pandas, metrics"])
    monkeypatch.setattr(interview_graph, "company_questions",
                        lambda company, round_, k: {"questions": interview_graph.split_questions(cred)})
    monkeypatch.setattr(interview_graph, "get_retriever", lambda: SimpleNamespace(chunks=[cred, other]))
    setup = {"company": "CRED", "round": "technical", "mode": "company_specific", "n": 4, "role": "Data Analyst"}
    questions, note, notes = interview_graph.gather_questions(setup)
    assert [q["question"] for q in questions] == ["Write a SQL query for the second highest salary?"]
    assert questions[0]["title"] == "Tiger · Data Analyst"
    assert "Android / mobile" in note
    assert interview_graph.source_text(0, 1, 3, setup) == ("1 asked to Data Analyst at other companies, "
                                                           "3 practice questions written for this round")
    assert notes == ["About 30 minutes: SQL joins, Pandas, metrics"]  # context for the generated questions
    # Questions from another round are never used, even when retrieval relaxed the round filter.
    questions, note, _ = interview_graph.gather_questions({**setup, "round": "hr"})
    assert questions == [] and note == ""


def test_in_round():
    items = [{"question": "a", "round": "coding"}, {"question": "b", "round": "hr"}, {"question": "c", "round": "communication"}]
    assert [q["question"] for q in interview_graph.in_round(items, "hr")] == ["b", "c"]
    assert [q["question"] for q in interview_graph.in_round(items, "coding")] == ["a"]


def test_round_notes_never_asked():
    items = [{"question": "1.5 hours with the Head of Mobile Engineering: past roles, design an analytics SDK",
              "topic_tags": ["system design"]},
             {"question": "How would you design an analytics SDK for a mobile app?", "topic_tags": ["system design"]}]
    assert [q["question"] for q in interview_graph.pick_questions(items, 5)] == [items[1]["question"]]
    assert interview_graph.is_round_note("Two coding problems: one medium, one hard.")
    assert interview_graph.is_round_note("Mixed technical and managerial questions.")
    assert not interview_graph.is_round_note("Find a word in a 2D character grid")


def test_generated_questions_get_role_and_notes():
    prompts = []

    class Fake:
        def invoke(self, prompt):
            prompts.append(prompt)
            return SimpleNamespace(question="Explain GROUP BY vs HAVING?", topic="sql")

    setup = {"company": "CRED", "round": "technical", "mode": "company_specific", "role": "Data Analyst"}
    out = interview_graph.generate_questions(setup, [], 1, llm=Fake(), notes=["About 30 minutes: SQL joins"])
    assert out[0]["generated"] and "Data Analyst" in prompts[0] and "(round summary) About 30 minutes" in prompts[0]


def test_data_fallback_pool():
    class Broken:
        def invoke(self, prompt):
            raise RuntimeError("down")

    setup = {"company": "CRED", "round": "technical", "mode": "company_specific", "role": "Data Analyst"}
    out = interview_graph.generate_questions(setup, [], 2, llm=Broken())
    assert all(q["topic"] in ("sql", "statistics") for q in out)


def test_hr_round_keeps_behavioural_questions(monkeypatch):
    items = [{"question": "How was OOP applied in your projects?", "round": "hr", "topic_tags": ["oops"]},
             {"question": "Why do you want to join us?", "round": "hr", "topic_tags": ["behavioural"]}]
    monkeypatch.setattr(interview_graph, "company_questions", lambda company, round_, k: {"questions": items})
    setup = {"company": "Zoho", "round": "hr", "mode": "hr", "n": 3, "role": None}
    questions, _, _ = interview_graph.gather_questions(setup)
    assert [q["question"] for q in questions] == ["Why do you want to join us?"]


def test_technical_session_drops_hr_questions_from_combined_round():
    """A "Technical + HR" round is labelled technical; its HR bullets must not reach a technical session."""
    items = [
        {"question": "DELETE vs DROP vs TRUNCATE", "round": "technical", "topic_tags": ["sql", "dbms"]},
        {"question": "Relocation and night shifts", "round": "technical", "topic_tags": ["behavioural"]},
        {"question": "Tell me about yourself", "round": "technical", "topic_tags": []},
        {"question": "Find the second highest salary", "round": "technical", "topic_tags": []},
        {"question": "Walk me through your final-year project", "round": "technical", "topic_tags": ["projects"]},
    ]
    kept = [q["question"] for q in interview_graph.in_round(items, "technical")]
    assert kept == ["DELETE vs DROP vs TRUNCATE", "Find the second highest salary",
                    "Walk me through your final-year project"]


def test_hr_session_picks_up_hr_questions_from_combined_round(monkeypatch):
    chunk = RetrievedChunk(
        chunk_id="t4",
        text="Company: TCS | Role: SDE | Round: technical\n- OOP basics (topic: oops)\n"
             "- Relocation and night shifts (topic: behavioural)",
        metadata={"doc_type": "experience", "company": "TCS", "round": "technical", "role": "SDE",
                  "round_name": "Round 4 — Technical + HR Interview"})
    monkeypatch.setattr(interview_graph, "get_retriever", lambda: SimpleNamespace(chunks=[chunk]))
    assert [q["question"] for q in interview_graph.combined_hr_questions("TCS")] == ["Relocation and night shifts"]
    assert interview_graph.combined_hr_questions("Infosys") == []
