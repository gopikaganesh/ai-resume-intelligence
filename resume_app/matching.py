"""Explainable role matching; TF-IDF + cosine similarity and weighted skill coverage."""
import json
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .skills import skill_statuses

DATA = Path(__file__).parent / "data"
ROLES = json.loads((DATA / "roles.json").read_text(encoding="utf8"))
ROADMAP = json.loads((DATA / "roadmap.json").read_text(encoding="utf8"))
ROLE_BY_NAME = {r["name"]: r for r in ROLES}


def weighted_coverage(required: dict, statuses: dict) -> float:
    scores = {"available": 1.0, "needs_improvement": 0.5}
    return sum(weight * scores.get(statuses.get(name), 0) for name, weight in required.items()) / sum(required.values())


def rank_roles(profile: dict, skills: list[dict]) -> list[dict]:
    statuses = skill_statuses(skills)
    # Only skills accepted by the user plus non-contact profile sections enter comparison.
    # This is content-based retrieval, not a model trained on hiring decisions.
    candidate = " ".join(list(statuses) * 2 + [profile.get(k, "")[:3000] for k in ("education", "projects", "experience", "internships", "certifications")])
    documents = [r["description"] + " " + " ".join(r["skills"]) for r in ROLES]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)
    vectors = vectorizer.fit_transform(documents)
    similarities = cosine_similarity(vectorizer.transform([candidate]), vectors)[0]
    ranked = []
    for role, similarity in zip(ROLES, similarities):
        req = role["skills"]
        coverage = weighted_coverage(req, statuses)
        score = round(100 * (0.8 * coverage + 0.2 * float(similarity)))
        matches = [s for s in req if statuses.get(s) == "available"]
        improving = [s for s in req if statuses.get(s) == "needs_improvement"]
        missing = [s for s in req if s not in statuses]
        ranked.append({"name": role["name"], "description": role["description"], "score": score,
                       "coverage": round(100 * coverage), "similarity": round(100 * float(similarity)),
                       "matches": matches, "improving": improving, "missing": missing,
                       "explanation": ("Confirmed matches: " + ", ".join(matches) + ". " if matches else "No fully confirmed required skills yet. ")
                       + ("Skills to develop: " + ", ".join(improving + missing) + "." if improving or missing else "All listed requirements are demonstrated in the reviewed profile.")})
    return sorted(ranked, key=lambda r: (-r["score"], -r["coverage"], r["name"]))


def skill_gap(role_name: str, skills: list[dict]) -> dict:
    role = ROLE_BY_NAME[role_name]
    statuses = skill_statuses(skills)
    available, missing, improving, roadmap = [], [], [], []
    for skill, priority in sorted(role["skills"].items(), key=lambda t: (-t[1], t[0])):
        state = statuses.get(skill, "missing")
        entry = {"skill": skill, "priority": priority}
        if state == "available":
            available.append(entry)
            continue
        bucket = improving if state == "needs_improvement" else missing
        bucket.append(entry)
        roadmap.append({**entry, "status": state, "activity": ROADMAP.get(skill, "Study the fundamentals and complete one small practice project.")})
    return {"role": role_name, "description": role["description"], "available": available,
            "missing": missing, "improving": improving, "roadmap": roadmap}


def resume_suggestions(profile: dict, gap: dict) -> list[str]:
    suggestions = []
    if not profile.get("education", "").strip():
        suggestions.append("Add your actual education, qualification and completion year, if relevant.")
    if not profile.get("projects", "").strip():
        suggestions.append("Include genuine projects, coursework or portfolio work; describe what you personally did.")
    if not (profile.get("experience", "").strip() or profile.get("internships", "").strip()):
        suggestions.append("If you have genuine internships, volunteer work or experience, describe your responsibilities. Do not invent experience.")
    if not profile.get("skills", "").strip():
        suggestions.append("Add a clearly labelled skills section listing only tools and skills you can demonstrate.")
    suggestions.append("For each real project, describe the problem, your contribution, tools used and a measurable result only if you can verify it.")
    suggestions.append("Use clear section headings, consistent dates and concise bullet points; review the extracted text for errors.")
    focus = [s["skill"] for s in gap["roadmap"][:4]]
    if focus:
        suggestions.append("For your selected role, build or practise: " + ", ".join(focus) + ". Add them to your resume only after you can demonstrate them.")
    return suggestions
