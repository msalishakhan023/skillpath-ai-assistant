import re


def _tokenize(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9\s\+\-/]", " ", (text or "").lower())
    return {tok for tok in cleaned.split() if len(tok) > 1}


def _normalize_skill(skill: str) -> str:
    return re.sub(r"\s+", " ", (skill or "").strip().lower())


def is_skill_matched(skill: str, text_corpus: str) -> bool:
    """Exact, phrase, ya meaningful token overlap se check karta hai ke skill match hui ya nahi."""
    norm = _normalize_skill(skill)
    corpus_low = (text_corpus or "").lower()
    if not norm or not corpus_low:
        return False

    base_part = re.sub(r"\([^)]*\)", "", norm).strip()
    paren_parts = re.findall(r"\(([^)]*)\)", norm)

    candidates = [norm]
    if base_part and base_part != norm:
        candidates.append(base_part)
    for p in paren_parts:
        for sub in re.split(r"[,/]", p):
            sub = sub.strip()
            if len(sub) >= 2:
                candidates.append(sub)

    for cand in candidates:
        if len(cand) <= 3:
            if re.search(r"(?<![a-z0-9])" + re.escape(cand) + r"(?![a-z0-9])", corpus_low):
                return True
        else:
            if cand in corpus_low:
                return True

    skill_tokens = _tokenize(base_part or norm)
    corpus_tokens = _tokenize(corpus_low)
    ignore = {
        "and", "or", "with", "for", "the", "of", "in", "to",
        "basics", "concepts", "skills"
    }
    meaningful = {t for t in skill_tokens if t not in ignore}

    if len(meaningful) >= 2:
        overlap = meaningful.intersection(corpus_tokens)
        if len(overlap) >= 2 or (len(overlap) / len(meaningful)) >= 0.6:
            return True

    return False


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
    combined_text = f"{title} {content}"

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

    matched = [
        skill for skill in candidate_skills if is_skill_matched(skill, combined_text)
    ]

    if candidate_skills:
        match_pct = round((len(matched) / len(candidate_skills)) * 100, 1)
    else:
        match_pct = 50.0

    estimated_salary = extract_salary_pkr(combined_text)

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
    """Har missing skill ke liye alag, role-aware actionable plan banata hai."""
    role_label = target_role.strip() or "your target role"
    roadmap = []

    soft_keywords = {
        "teamwork", "collaboration", "communication", "critical thinking",
        "problem solving", "project management", "leadership", "presentation"
    }

    for idx, skill in enumerate(missing_skills[:6], start=1):
        clean_skill = skill.strip()
        low = clean_skill.lower()

        if any(k in low for k in soft_keywords):
            action = (
                f"Practice {clean_skill} through two concrete artifacts: write a structured "
                f"architecture/decision post or conduct a timed mock scenario tailored to {role_label}."
            )
            proof = (
                f"Publish a concise case-study note or walkthrough showing how you resolved "
                f"trade-offs and communicated results."
            )
        elif any(k in low for k in ["cloud", "aws", "gcp", "azure", "docker", "git", "deployment", "mlops"]):
            action = (
                f"Take one existing project or model for {role_label} and containerize/deploy it "
                f"using {clean_skill} with automated setup instructions."
            )
            proof = (
                f"GitHub repo with Dockerfile/deployment config, live/local run steps, and before/after setup notes."
            )
        elif any(k in low for k in ["data", "sql", "pandas", "visualization", "statistics", "preprocessing"]):
            action = (
                f"Run an end-to-end data cleaning, exploratory analysis, and metric-driven report "
                f"focused on {clean_skill} relevant to {role_label}."
            )
            proof = (
                f"Notebook + summary report highlighting data anomalies fixed, charts, and key takeaways."
            )
        else:
            action = (
                f"Implement a focused hands-on module using {clean_skill} that solves a real "
                f"sub-problem for {role_label}, complete with tests or evaluation metrics."
            )
            proof = (
                f"Clean code repository with clear README, sample input/output, and recorded performance metrics."
            )

        roadmap.append({
            "step": idx,
            "skill": clean_skill,
            "week": f"Week {idx}",
            "action": action,
            "proof": proof,
        })

    return roadmap
