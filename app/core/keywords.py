"""Keyword normalisation for ATS matching.

`normalize_keyword("JS") == "javascript"`, `normalize_keyword("Postgres") == "postgresql"`.
SKILL_VOCAB is used as a no-LLM fallback for JD keyword extraction and for tests.
"""

import re

SYNONYMS: dict[str, str] = {
    "js": "javascript", "ts": "typescript", "py": "python", "golang": "go",
    "ml": "machine learning", "dl": "deep learning", "ai": "artificial intelligence",
    "nlp": "natural language processing", "genai": "generative ai",
    "llm": "large language models", "llms": "large language models",
    "postgres": "postgresql", "psql": "postgresql", "mongo": "mongodb", "mysql db": "mysql",
    "k8s": "kubernetes", "aws cloud": "aws", "amazon web services": "aws", "gcp": "google cloud",
    "ms azure": "azure", "react.js": "react", "reactjs": "react", "node": "node.js", "nodejs": "node.js",
    "express.js": "express", "expressjs": "express", "next.js": "nextjs", "vue.js": "vue",
    "c plus plus": "c++", "cpp": "c++", "c sharp": "c#", "csharp": "c#", ".net": "dotnet",
    "oop": "oops", "object oriented programming": "oops", "object-oriented programming": "oops",
    "dsa": "data structures", "data structures and algorithms": "data structures", "algorithms": "data structures",
    "dbms": "database management", "databases": "database management", "rdbms": "database management",
    "os": "operating systems", "operating system": "operating systems", "cn": "computer networks",
    "networking": "computer networks", "rest": "rest api", "restful": "rest api", "rest apis": "rest api",
    "ci/cd": "ci cd", "cicd": "ci cd", "github": "git", "version control": "git",
    "scikit-learn": "sklearn", "scikit learn": "sklearn", "tf": "tensorflow", "pytorch": "pytorch",
    "power bi": "powerbi", "ms excel": "excel", "spring boot": "springboot", "html5": "html", "css3": "css",
    "communication": "communication skills", "problem-solving": "problem solving",
}

SKILL_VOCAB: list[str] = sorted({
    # Single letters ("c", "r") are left out: they match too much noise ("R&D", "Plan C").
    "python", "java", "c++", "c#", "javascript", "typescript", "go", "kotlin", "swift", "sql",
    "react", "angular", "vue", "node.js", "express", "django", "flask", "fastapi", "springboot", "nextjs",
    "html", "css", "rest api", "graphql", "microservices", "system design",
    "mysql", "postgresql", "mongodb", "redis", "database management",
    "aws", "azure", "google cloud", "docker", "kubernetes", "linux", "git", "ci cd", "jenkins",
    "machine learning", "deep learning", "natural language processing", "computer vision",
    "large language models", "generative ai", "tensorflow", "pytorch", "sklearn", "pandas", "numpy",
    "data structures", "oops", "operating systems", "computer networks", "unit testing", "agile",
    "excel", "powerbi", "tableau", "spark", "hadoop", "kafka", "android", "flutter",
    "communication skills", "problem solving", "teamwork",
})


def normalize_keyword(word: str) -> str:
    """Lower-case, squeeze spaces and map synonyms to one canonical spelling."""
    w = re.sub(r"\s+", " ", word.strip().lower())
    return SYNONYMS.get(w, w)


def _variants(keyword: str) -> set[str]:
    """The keyword plus every synonym that maps to it."""
    return {keyword} | {alias for alias, canon in SYNONYMS.items() if canon == keyword}


def text_contains(text: str, keyword: str) -> bool:
    """Whole-word, case-insensitive match of a keyword or any of its synonyms in text."""
    lowered = text.lower()
    for v in _variants(keyword):
        if re.search(rf"(?<![a-z0-9+#]){re.escape(v)}(?![a-z0-9+#])", lowered):
            return True
    return False


def vocab_keywords(text: str, limit: int = 25) -> list[str]:
    """Rule-based fallback: known skills mentioned in the text, in order of first appearance."""
    found = [(m.start(), kw) for kw in SKILL_VOCAB
             if (m := re.search(rf"(?<![a-z0-9+#]){re.escape(kw)}(?![a-z0-9+#])", text.lower()))]
    synonyms = [(m.start(), canon) for alias, canon in SYNONYMS.items()
                if (m := re.search(rf"(?<![a-z0-9+#]){re.escape(alias)}(?![a-z0-9+#])", text.lower()))]
    ordered: list[str] = []
    for _, kw in sorted(found + synonyms):
        if kw not in ordered:
            ordered.append(kw)
    return ordered[:limit]
