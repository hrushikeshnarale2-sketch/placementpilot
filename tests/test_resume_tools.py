import docx
import pytest

from app.core.schemas import BulletRewrite, BulletRewrites, JDKeywords, ResumeFields
from app.tools import resume_tools as rt

JD = "We need Python, JavaScript, PostgreSQL, Docker and Kubernetes skills plus REST APIs and good communication."


def test_extract_text_pdf(resume_pdf):
    text, pages = rt.extract_text(str(resume_pdf))
    assert "asha@example.com" in text and pages == 1


def test_extract_text_docx(tmp_path):
    path = tmp_path / "r.docx"
    d = docx.Document()
    d.add_paragraph("Asha Rao - Python developer")
    d.save(path)
    text, pages = rt.extract_text(str(path))
    assert "Python developer" in text and pages == 1


def test_extract_text_rejects_other_types(tmp_path):
    (tmp_path / "r.txt").write_text("x")
    with pytest.raises(ValueError):
        rt.extract_text(str(tmp_path / "r.txt"))


def test_parse_resume_tool_success(resume_pdf, fake_llm):
    fake_llm(ResumeFields(name="Asha Rao", email="asha@example.com", skills=["Python"]))
    out = rt.parse_resume.invoke({"file_path": str(resume_pdf)})
    assert out["name"] == "Asha Rao" and out["page_count"] == 1 and out["text_chars"] > 50
    assert "raw_text" not in out and out["resume_path"] == str(resume_pdf)


def test_ats_tool_accepts_resume_path_and_caches_parse(resume_pdf, fake_llm):
    llm = fake_llm(ResumeFields(name="Asha", email="a@x.com", skills=["Python", "SQL"]), JDKeywords(keywords=["python"]),
                   JDKeywords(keywords=["sql"]))
    a = rt.ats_score.invoke({"resume_path": str(resume_pdf), "jd_text": JD})
    b = rt.ats_score.invoke({"resume_path": str(resume_pdf), "jd_text": JD})
    assert a["matched_keywords"] == ["python"] and b["matched_keywords"] == ["sql"]
    assert len(llm.prompts) == 3  # one resume parse (then cached) + two keyword calls


def test_parse_resume_tool_missing_file():
    out = rt.parse_resume.invoke({"file_path": "nope.pdf"})
    assert "error" in out and "hint" in out


def test_parse_resume_tool_llm_failure(resume_pdf, fake_llm):
    fake_llm(RuntimeError("rate limited"))
    assert "error" in rt.parse_resume.invoke({"file_path": str(resume_pdf)})


def test_keyword_match_uses_synonyms(sample_resume):
    matched, missing = rt.keyword_match(sample_resume, ["javascript", "postgresql", "docker", "kubernetes"])
    assert matched == ["javascript", "postgresql"] and missing == ["docker", "kubernetes"]


def test_compute_ats_is_deterministic_and_explained(sample_resume):
    kws = ["python", "javascript", "postgresql", "docker"]
    a = rt.compute_ats(sample_resume, JD, kws)
    b = rt.compute_ats(sample_resume, JD, kws)
    assert a == b
    assert set(a.breakdown) == {"keyword", "semantic", "section", "impact", "format"}
    assert a.breakdown["keyword"] == 100.0 and a.breakdown["section"] == 100.0  # 3 of 4 = full marks (KEYWORD_FULL)
    assert a.breakdown["impact"] == pytest.approx(66.7, abs=0.1)  # 1 of 3 bullets has a number; half = full marks
    expected = round(sum(rt.WEIGHTS[k] * v for k, v in a.breakdown.items()))
    assert a.score == expected and 0 <= a.score <= 100


def test_format_penalties(sample_resume):
    long = sample_resume.model_copy(update={"page_count": 3, "phone": None})
    score, issues = rt.format_score(long)
    assert score == 50 and len(issues) == 2


def test_ats_tool_with_llm_keywords(sample_resume, fake_llm):
    fake_llm(JDKeywords(keywords=["Python", "JS", "Docker"]))
    out = rt.ats_score.invoke({"resume": sample_resume.model_dump(), "jd_text": JD})
    assert out["matched_keywords"] == ["python", "javascript"] and out["missing_keywords"] == ["docker"]


def test_ats_tool_falls_back_to_vocab_when_llm_fails(sample_resume, fake_llm):
    fake_llm(RuntimeError("no key"))
    out = rt.ats_score.invoke({"resume": sample_resume.model_dump(), "jd_text": JD})
    assert "docker" in out["missing_keywords"] and "python" in out["matched_keywords"]


def test_ats_tool_invalid_input(sample_resume):
    assert "error" in rt.ats_score.invoke({"resume": sample_resume.model_dump(), "jd_text": "short"})
    assert "error" in rt.ats_score.invoke({"resume": {"name": "x"}, "jd_text": JD})


def test_weakest_bullets_prefers_unmeasured_weak_verbs(sample_resume):
    worst = rt.weakest_bullets(sample_resume)
    assert "Helped the team with testing" in worst and "Built a REST API with FastAPI serving 500 users" not in worst


def test_rewrite_bullets_tool(sample_resume, fake_llm):
    llm = fake_llm(BulletRewrites(rewrites=[BulletRewrite(original="Helped the team with testing",
                                                           improved="Automated [N] tests ...", reason="verb + metric")]))
    out = rt.rewrite_bullets.invoke({"resume": sample_resume.model_dump(), "keywords": ["pytest"]})
    assert out["rewrites"][0]["improved"].startswith("Automated")
    assert "pytest" in llm.prompts[0] and "Never invent numbers" in llm.prompts[0]


def test_skills_imply_related_keywords_and_soft_skills_are_not_scored(sample_resume):
    resume = sample_resume.model_copy(update={"skills": ["MySQL", "React"], "raw_text": "Built apps with MySQL and React"})
    matched, missing = rt.keyword_match(resume, ["sql", "javascript", "kubernetes"])
    assert matched == ["sql", "javascript"] and missing == ["kubernetes"]
    report = rt.compute_ats(resume, JD, ["sql", "communication skills"])
    assert report.breakdown["keyword"] == 100.0 and "communication skills" not in report.missing_keywords
    assert any("communication skills" in s for s in report.suggestions)


def test_phrase_keywords_match_when_all_words_appear(sample_resume):
    resume = sample_resume.model_copy(update={"raw_text": "Followed the software development lifecycle in a team"})
    assert rt.keyword_match(resume, ["software development lifecycle"])[0] == ["software development lifecycle"]
