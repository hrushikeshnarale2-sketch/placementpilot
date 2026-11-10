"""Group job titles into role families so questions for one role are not asked for another.

"Data Analyst" and "SDE (Android)" at the same company need different technical questions, but titles
vary a lot ("Graduate Analyst" at a bank is a software role). A few keyword rules are enough here.
"""

import re

# Checked in order: the first family whose pattern matches wins. Anything else is "software".
FAMILIES: list[tuple[str, str]] = [
    ("data", r"\bdata\b|business analyst|analytics|\bml\b|machine learning|\bai\b|\bbi\b|statistic"),
    ("mobile", r"android|\bios\b|mobile|flutter|react native"),
    ("frontend", r"front ?end|\bui\b|web developer"),
    ("devops", r"devops|\bsre\b|site reliability|cloud engineer"),
    ("testing", r"\bqa\b|\btest|quality"),
]
LABELS = {"data": "data / analytics", "mobile": "Android / mobile", "frontend": "frontend",
          "devops": "DevOps / cloud", "testing": "QA / testing", "software": "software engineering"}


def role_family(role: str | None) -> str | None:
    """Family for a job title, or None when there is no title."""
    if not role or not role.strip():
        return None
    lowered = role.lower()
    return next((fam for fam, pattern in FAMILIES if re.search(pattern, lowered)), "software")


def same_family(question_role: str | None, target_role: str | None) -> bool:
    """True when a question asked for `question_role` suits a student aiming for `target_role`.

    Families must match exactly, so a Software Engineer is not asked Android lifecycle questions either.
    An unknown target accepts everything.
    """
    target = role_family(target_role)
    if target is None:
        return True
    source = role_family(question_role) or "software"
    return source == target


def role_in_text(text: str) -> str | None:
    """A role named in a chat message: "... for the Data Analyst role" or a family keyword such as "data analyst"."""
    m = re.search(r"\bfor (?:the |a |an )?([a-z][a-z /+-]{2,40}?) (?:role|position|profile)\b", text, re.I)
    if m:
        return m.group(1).strip()
    m = re.search(r"\b(data (?:analyst|scientist|engineer)|business analyst|ml engineer|android developer|"
                  r"ios developer|frontend developer|front end developer|devops engineer|qa engineer)\b", text, re.I)
    return m.group(1) if m else None
