import pytest

from app.core.weakness import compute_weak_topics

QUESTIONS = [
    {"topic_tags": ["dynamic programming", "arrays"]},
    {"topic_tags": ["dynamic programming"]},
    {"topic_tags": ["graphs", "os"]},
    {"topic_tags": ["arrays"]},
]


def test_formula_matches_spec():
    lc = {"by_topic": {"arrays": 30, "dynamic programming": 6, "graphs": 0}}
    report = compute_weak_topics(QUESTIONS, leetcode=lc, target_company="Acme")
    by = {w.topic: w for w in report.weak_topics}
    assert by["dynamic programming"].weakness == pytest.approx(0.5 * (1 - 6 / 30))
    assert by["graphs"].weakness == pytest.approx(0.25)
    assert "arrays" not in by  # solved >= benchmark -> weakness 0
    assert [w.topic for w in report.weak_topics] == ["dynamic programming", "graphs"]
    assert report.strong_topics == ["arrays"]


def test_theory_topics_not_scored_but_recommended():
    report = compute_weak_topics(QUESTIONS, leetcode={"by_topic": {}})
    assert "os" not in {w.topic for w in report.weak_topics}
    assert any("os" in r for r in report.recommendations)


def test_codeforces_and_leetcode_are_summed_and_errors_ignored():
    report = compute_weak_topics(QUESTIONS, leetcode={"by_topic": {"graphs": 10}},
                                 codeforces={"by_topic": {"graphs": 20}})
    assert "graphs" not in {w.topic for w in report.weak_topics}
    report = compute_weak_topics(QUESTIONS, leetcode={"error": "x", "hint": "y"})
    assert report.weak_topics[0].solved == 0


def test_no_questions_gives_no_weak_topics():
    assert compute_weak_topics([], leetcode={"by_topic": {}}).weak_topics == []
