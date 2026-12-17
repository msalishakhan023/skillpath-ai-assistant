import re


def _normalize_skill(skill: str) -> str:
    return re.sub(r"\s+", " ", skill.strip().lower())


def extract_salary_pkr(text: str):
    """Text se PKR figure nikalne ki koshish karta hai (e.g. '80k PKR', '120,000 PKR')."""
    if not text:
        return None

    k_match = re.search(r"\b(\d{2,3})\s*k\b", text, re.IGNORECASE)
    if k_match:
        return int(k_match.group(1)) * 1000

    num_match = re.search(
        r"(?:pkr|rs\.?|salary|stipend)?\s*(\d{2,3}(?:,\d{3})+|\d{5,6})\s*(?:pkr|rs\.?|/month|per month)?",
        text,
        re.IGNORECASE,
    )
    if num_match:
        val = int(num_match.group(1).replace(",", ""))
        if 10000 <= val <= 1000000:
            return val

    return None


def score_opportunity(item: dict, cv_result: dict | None, skill_filter_text: str = "") -> dict:
    """Har job/internship item ko CV skills aur filters ke mutabiq score deta hai."""
    title = item.get("title", "")
    content = item.get("content", "")
    combined_text = f"{title} {content}".lower()

    extracted_skills = []
    if cv_result:
        extracted_skills = [
            s.strip()
            for s in cv_result.get("extracted_skills", [])
            if isinstance(s, str) and s.strip()
        ]

    extra_skills = [
        s.strip() for s in skill_filter_text.split(",") if s.strip()
    ]

    candidate_skills = list(dict.fromkeys(extracted_skills + extra_skills))

    matched = []
    for skill in candidate_skills:
        norm = _normalize_skill(skill)
        if norm and re.search(r"\b" + re.escape(norm) + r"\b", combined_text):
            matched.append(skill)

    if candidate_skills:
        match_pct = round((len(matched) / len(candidate_skills)) * 100, 1)
    else:
        match_pct = 50.0

    estimated_salary = extract_salary_pkr(f"{title} {content}")

    return {
        **item,
        "matched_skills": matched,
        "match_score": match_pct,
        "estimated_salary_pkr": estimated_salary,
    }


def filter_opportunities(
    scored_items: list[dict],
    min_match: int = 0,
    min_salary: int = 0,
    max_salary: int = 300000,
    cv_loaded: bool = False,
) -> list[dict]:
    """Sliders ke mutabiq scored opportunities ko filter aur sort karta hai."""
    filtered = []

    for item in scored_items:
        score = item.get("match_score", 0.0)
        sal = item.get("estimated_salary_pkr")

        if cv_loaded and score < min_match:
            continue

        if sal is not None:
            if sal < min_salary:
                continue
            if max_salary < 300000 and sal > max_salary:
                continue

        filtered.append(item)

    filtered.sort(key=lambda x: x.get("match_score", 0.0), reverse=True)
    return filtered


def build_skill_roadmap(missing_skills: list[str], target_role: str = "") -> list[dict]:
    """Missing skills ke liye actionable micro-plan banata hai."""
    roadmap = []
    for idx, skill in enumerate(missing_skills[:6], start=1):
        clean_skill = skill.strip()
        roadmap.append({
            "step": idx,
            "skill": clean_skill,
            "week": f"Week {idx}",
            "action": (
                f"Build a small hands-on mini-project or lab demonstrating "
                f"{clean_skill} for {target_role or 'your target role'}."
            ),
            "proof": (
                f"Add a documented GitHub repo / README + measurable result "
                f"showing {clean_skill} in action."
            ),
        })
    return roadmap