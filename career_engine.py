import re


def _tokenize(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9\s\+\-/]", " ", (text or "").lower())
    return {tok for tok in cleaned.split() if len(tok) > 1}


def _normalize_skill(skill: str) -> str:
    return re.sub(r"\s+", " ", (skill or "").strip().lower())


def is_skill_matched(skill: str, text_corpus: str) -> bool:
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


def simulate_readiness_with_gains(cv_result: dict | None, simulated_skills: list[str]) -> dict:
    """Simulated skills مکمل کرنے کے بعد نیا Readiness Score اور ATS اسکور نکالتا ہے۔"""
    if not cv_result:
        return {
            "score": 0.0,
            "ats_10": 0,
            "have_count": 0,
            "missing_after": [],
            "reason": "Upload a CV to calculate readiness.",
        }

    base_have = list(cv_result.get("matched_skills", []) or [])
    base_miss = list(cv_result.get("missing_skills", []) or [])
    req = list(cv_result.get("required_skills", []) or [])

    sim_set = {_normalize_skill(s) for s in simulated_skills}

    new_have = list(base_have)
    still_missing = []

    for m in base_miss:
        if _normalize_skill(m) in sim_set:
            if m not in new_have:
                new_have.append(m)
        else:
            still_missing.append(m)

    if req:
        score = round((len(new_have) / max(len(req), 1)) * 100, 1)
        score = min(100.0, score)
        ats_10 = max(1, min(10, round((len(new_have) / max(len(req), 1)) * 10)))
    else:
        total = max(1, len(new_have) + len(still_missing))
        score = round((len(new_have) / total) * 100, 1)
        ats_10 = max(2, min(10, round(score / 10)))

    if still_missing:
        top_g = ", ".join(str(x) for x in still_missing[:2])
        reason = f"Add proof for {top_g} to reach higher role alignment."
    else:
        reason = "All core role requirements are covered in your profile."

    return {
        "score": score,
        "ats_10": ats_10,
        "have_list": new_have,
        "missing_after": still_missing,
        "reason": reason,
    }


def extract_salary_pkr(text: str):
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
    title = item.get("title", "")
    content = item.get("content", "")
    combined_text = f"{title} {content}"

    extracted_skills = []
    required_skills = []
    if cv_result:
        extracted_skills = [
            s.strip()
            for s in cv_result.get("extracted_skills", [])
            if isinstance(s, str) and s.strip()
        ]
        required_skills = [
            s.strip()
            for s in cv_result.get("required_skills", [])
            if isinstance(s, str) and s.strip()
        ]

    extra_skills = [s.strip() for s in skill_filter_text.split(",") if s.strip()]
    candidate_skills = list(dict.fromkeys(extracted_skills + extra_skills))

    matched_user_skills = [
        skill for skill in candidate_skills if is_skill_matched(skill, combined_text)
    ]

    user_corpus = " ".join(candidate_skills)
    missing_for_job = []
    for req_skill in required_skills:
        in_user = is_skill_matched(req_skill, user_corpus)
        in_job = is_skill_matched(req_skill, combined_text)
        if not in_user and (in_job or len(missing_for_job) < 4):
            if req_skill not in missing_for_job:
                missing_for_job.append(req_skill)

    if not missing_for_job and cv_result:
        for cv_miss in cv_result.get("missing_skills", [])[:3]:
            if cv_miss not in missing_for_job:
                missing_for_job.append(cv_miss)

    if required_skills:
        role_req_matched = [r for r in required_skills if is_skill_matched(r, user_corpus)]
        job_req_hit = [r for r in required_skills if is_skill_matched(r, combined_text)]
        if job_req_hit:
            hit_with_user = [r for r in job_req_hit if is_skill_matched(r, user_corpus)]
            match_pct = round((len(hit_with_user) / len(job_req_hit)) * 100, 1)
        else:
            match_pct = round((len(role_req_matched) / len(required_skills)) * 100, 1)
    elif candidate_skills:
        match_pct = round((len(matched_user_skills) / len(candidate_skills)) * 100, 1)
    else:
        match_pct = 50.0

    estimated_salary = extract_salary_pkr(combined_text)

    return {
        **item,
        "matched_skills": matched_user_skills,
        "missing_skills_for_job": missing_for_job[:4],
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


def build_14_day_plan(missing_skills: list[str], target_role: str = "") -> list[dict]:
    role = target_role.strip() or "Target Role"
    skills = [s.strip() for s in missing_skills if s.strip()][:4]
    if not skills:
        skills = [f"{role} Core Practice", "Portfolio Project"]

    plan = []
    days_per_skill = max(2, 14 // len(skills))
    current_day = 1

    for idx, sk in enumerate(skills):
        end_day = 14 if idx == len(skills) - 1 else min(14, current_day + days_per_skill - 1)
        plan.append({
            "days": f"Days {current_day}-{end_day}",
            "skill": sk,
            "task": f"Build one hands-on deliverable in {sk} aligned with {role} and document real output.",
            "milestone": f"Completed {sk} proof added to portfolio.",
        })
        current_day = end_day + 1
        if current_day > 14:
            break

    return plan
