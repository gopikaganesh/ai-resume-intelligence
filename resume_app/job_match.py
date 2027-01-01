"""Request-only job description comparison using reviewed candidate evidence."""
from .skills import PATTERNS
from .matching import ROADMAP

LIMIT = 12000


def compare_job(text, skills):
    reviewed = {s["name"]: s for s in skills}
    groups = {"Confirmed matches": [], "Needs improvement": [], "Missing or not confirmed": []}
    for name, pattern in sorted(PATTERNS.items()):
        match = pattern.search(text)
        if not match:
            continue
        skill = reviewed.get(name, {})
        status = skill.get("status", "missing")
        group = {"available": "Confirmed matches", "needs_improvement": "Needs improvement"}.get(
            status, "Missing or not confirmed")
        left, right = max(0, match.start() - 65), match.end() + 65
        groups[group].append({
            "name": name, "status": status.replace("_", " "),
            "before": ("..." if left else "") + text[left:match.start()],
            "mention": match.group(), "after": text[match.end():right] + ("..." if right < len(text) else ""),
            "evidence": skill.get("evidence") if status in ("available", "needs_improvement") else None,
            "next": ("Describe a real project and what you achieved with " + name + "."
                     if status == "available" else ROADMAP.get(name) or
                     f"Try a small {name} exercise and document what you learned before claiming this skill.")
        })
    total = sum(map(len, groups.values()))
    count = len(groups["Confirmed matches"])
    return dict(groups=groups, total=total, count=count,
                percent=round(100 * count / total, 1) if total else None)
