"""Evidence-based explicit and inferred skill discovery."""
import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
ALIASES = json.loads((DATA / "skills.json").read_text(encoding="utf8"))
RULES = json.loads((DATA / "inference.json").read_text(encoding="utf8"))
PATTERNS = {
    skill: re.compile(r"(?<!\w)(?:" + "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True)) + r")(?!\w)", re.I)
    for skill, aliases in ALIASES.items()
}
INFERENCE = [(r["skill"], re.compile(r["pattern"], re.I), r["reason"]) for r in RULES]


def evidence_lines(text: str):
    """Keep short original sentences/lines as inspectable evidence."""
    return [s.strip()[:600] for s in re.split(r"\n+|(?<=[.!?])\s+", text or "") if s.strip()]


def discover(profile: dict) -> list[dict]:
    """Direct mentions are not verified proficiency; transferable skills are proposals."""
    entries = {}
    fields = ("skills", "projects", "experience", "internships", "certifications", "education", "activities", "other")
    for field in fields:
        for sentence in evidence_lines(profile.get(field, "")):
            for skill, pattern in PATTERNS.items():
                if skill not in entries and pattern.search(sentence):
                    entries[skill] = {"name": skill, "kind": "explicit", "evidence": sentence,
                                      "source": field, "reason": "Skill or recognised alias appears directly.",
                                      "status": "available"}
    for field in ("projects", "experience", "internships", "activities"):
        for sentence in evidence_lines(profile.get(field, "")):
            for skill, pattern, reason in INFERENCE:
                if skill not in entries and pattern.search(sentence):
                    entries[skill] = {"name": skill, "kind": "inferred", "evidence": sentence,
                                      "source": field, "reason": reason, "status": "unconfirmed"}
    return sorted(entries.values(), key=lambda e: (e["kind"] != "explicit", e["name"].lower()))


def skill_statuses(skills: list[dict]) -> dict:
    """Only user-accepted statuses count. 'Needs improvement' is half evidence."""
    return {s["name"]: s["status"] for s in skills if s["status"] in ("available", "needs_improvement")}
