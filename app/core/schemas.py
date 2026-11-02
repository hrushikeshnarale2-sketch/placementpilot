"""Pydantic models for every structured value that crosses a boundary (Part A10)."""

from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field

TaskType = Literal["dsa", "cs_fundamentals", "resume", "project", "mock_interview", "revision", "aptitude"]
InterviewMode = Literal["technical", "hr", "company_specific"]


class Profile(BaseModel):
    user_id: str
    name: str
    branch: str
    grad_year: int
    target_companies: list[str]
    target_roles: list[str]
    placement_date: date
    hours_per_day: float = Field(default=3.0, gt=0, le=16)
    github_username: str | None = None
    leetcode_username: str | None = None
    codeforces_handle: str | None = None


class Project(BaseModel):
    name: str
    tech_stack: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)
    link: str | None = None


class Experience(BaseModel):
    title: str
    organization: str
    duration: str | None = None
    bullets: list[str] = Field(default_factory=list)


class ResumeFields(BaseModel):
    """What the LLM extracts. `raw_text` and `page_count` are filled by Python, not the LLM."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    links: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)


class ResumeData(ResumeFields):
    raw_text: str
    page_count: int

    def all_bullets(self) -> list[str]:
        """Every bullet from projects and experience."""
        return [b for p in self.projects for b in p.bullets] + [b for e in self.experience for b in e.bullets]


class JDKeywords(BaseModel):
    """Structured output of prompt D10."""

    keywords: list[str] = Field(default_factory=list)
    must_have: list[str] = Field(default_factory=list)
    nice_to_have: list[str] = Field(default_factory=list)


class BulletRewrite(BaseModel):
    original: str
    improved: str
    reason: str


class BulletRewrites(BaseModel):
    rewrites: list[BulletRewrite] = Field(default_factory=list)


class ATSReport(BaseModel):
    score: int
    breakdown: dict[str, float]
    matched_keywords: list[str]
    missing_keywords: list[str]
    suggestions: list[str]
    rewritten_bullets: list[dict] = Field(default_factory=list)
    jd_source: str | None = None


class GitHubReport(BaseModel):
    username: str
    public_repos: int
    top_languages: dict[str, float]
    recommended_repos: list[dict]
    warnings: list[str]
    project_ideas: list[str]


class WeakTopic(BaseModel):
    topic: str
    company_freq: float
    solved: int
    weakness: float
    reason: str


class CodingReport(BaseModel):
    leetcode: dict | None = None
    codeforces: dict | None = None
    weak_topics: list[WeakTopic]
    strong_topics: list[str]
    target_company: str | None = None
    recommendations: list[str] = Field(default_factory=list)


class PlanTask(BaseModel):
    date: date
    start_time: time
    duration_min: int
    title: str
    type: TaskType
    details: str
    resource: str | None = None
    done: bool = False


class AllocatedTopic(BaseModel):
    topic: str
    category: TaskType
    hours: float = Field(ge=0)
    priority: int = Field(default=3, ge=1, le=5)
    order: int = 0
    resource_hint: str = ""


class TopicAllocation(BaseModel):
    """Structured output of prompt D11: the LLM decides WHAT to study; Python decides WHEN."""

    reasoning: str = ""
    category_hours: dict[str, float] = Field(default_factory=dict)
    topics: list[AllocatedTopic] = Field(default_factory=list)


class GraderOutput(BaseModel):
    """What the judge LLM returns (no `overall`: Python computes it)."""

    reasoning: str
    correctness: int = Field(ge=1, le=5)
    depth: int = Field(ge=1, le=5)
    clarity: int = Field(ge=1, le=5)
    structure: int = Field(ge=1, le=5)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    model_answer: str = ""
    citations: list[str] = Field(default_factory=list)


class AnswerGrade(GraderOutput):
    overall: float


class InterviewQuestion(BaseModel):
    """Structured output of prompt D5."""

    question: str
    topic: str
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    source: int | None = None
    generated: bool = False


AgentName = Literal["resume", "coding", "interview", "planner", "company_qa", "FINISH"]


class Route(BaseModel):
    reasoning: str
    next_agent: AgentName
