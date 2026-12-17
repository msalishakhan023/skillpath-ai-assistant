import streamlit as st
import sys
import os
import re
import csv
import time
import traceback
from datetime import datetime

# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import product
from cv_analyzer import analyze_cv_for_role

try:
    from career_engine import (
        score_opportunity,
        filter_opportunities,
        build_14_day_plan,
        compute_ats_estimate,
        is_skill_matched,
    )
except ImportError:
    st.error(
        "Missing `career_engine.py` in the repository root. "
        "Add `career_engine.py` to GitHub and reboot the app."
    )
    st.stop()

st.set_page_config(
    page_title="SkillPath AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

FEEDBACK_FILE = os.path.join(PROJECT_DIR, "feedback_log.csv")


# --------------------------------------------------
# 2. CUSTOM STYLING
# --------------------------------------------------

st.markdown("""
<style>
    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 3rem;
        max-width: 1180px;
    }

    .hero {
        padding: 24px 28px;
        border-radius: 18px;
        background: linear-gradient(120deg, #1e1b4b, #3730a3, #4f46e5);
        color: white;
        margin-bottom: 22px;
    }

    .hero h1 {
        color: white;
        margin-bottom: 4px;
    }

    .hero p {
        color: #e0e7ff;
        font-size: 15px;
        margin-bottom: 2px;
    }

    .readiness-card {
        padding: 22px;
        border-radius: 16px;
        border: 1px solid rgba(99, 102, 241, 0.25);
        background: rgba(99, 102, 241, 0.04);
        margin-bottom: 18px;
    }

    .score-big {
        font-size: 44px;
        font-weight: 800;
        line-height: 1.1;
        color: #3730a3;
    }

    .match-badge {
        display: inline-block;
        padding: 6px 12px;
        border-radius: 999px;
        font-weight: 700;
        font-size: 14px;
        background: rgba(16, 185, 129, 0.14);
        color: #047857;
    }

    .skill-have {
        padding: 6px 11px;
        margin: 4px 4px 4px 0;
        display: inline-block;
        border-radius: 8px;
        background: rgba(16, 185, 129, 0.14);
        color: #065f46;
        font-size: 13px;
        font-weight: 500;
    }

    .skill-miss {
        padding: 6px 11px;
        margin: 4px 4px 4px 0;
        display: inline-block;
        border-radius: 8px;
        background: rgba(239, 68, 68, 0.13);
        color: #991b1b;
        font-size: 13px;
        font-weight: 500;
    }

    [data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,0.22);
        padding: 14px;
        border-radius: 12px;
    }
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# 3. SESSION STATE
# --------------------------------------------------

defaults = {
    "messages": [],
    "pending_action": None,
    "feedback_given": set(),
    "cv_result": None,
    "score_history": [],
    "action_notice": None,
    "job_search_results": [],
    "job_search_query": "",
    "job_search_role_label": "",
    "saved_jobs": [],
    "applied_jobs": [],
    "focused_job_roadmap": None,
    "guided_output": None,
    "cohort_students": [
        {"name": "Student 01", "readiness": 68.0, "missing": ["SQL", "Git & GitHub"]},
        {"name": "Student 02", "readiness": 52.0, "missing": ["Python", "Communication", "SQL"]},
        {"name": "Student 03", "readiness": 74.0, "missing": ["Communication"]},
        {"name": "Student 04", "readiness": 45.0, "missing": ["Python", "SQL", "Communication"]},
        {"name": "Student 05", "readiness": 61.0, "missing": ["Communication", "Git & GitHub"]},
    ],
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# --------------------------------------------------
# 4. PRIVACY & FEEDBACK
# --------------------------------------------------

def mask_sensitive_data(text):
    text = re.sub(r'\b\d{5}-\d{7}-\d\b', '[CNIC MASKED]', str(text))
    text = re.sub(r'\b\d{11}\b', '[PHONE MASKED]', text)
    text = re.sub(r'[\w\.-]+@[\w\.-]+\.\w+', '[EMAIL MASKED]', text)
    return text


def save_feedback(message_index, rating):
    file_exists = os.path.exists(FEEDBACK_FILE)
    messages = st.session_state.messages
    user_query = ""
    for previous in reversed(messages[:message_index]):
        if previous["role"] == "user":
            user_query = mask_sensitive_data(previous["content"])
            break

    with open(FEEDBACK_FILE, "a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["timestamp", "message_index", "rating", "user_query"])
        writer.writerow([datetime.now().isoformat(), message_index, rating, user_query])


def record_student_in_cohort(cv_res: dict):
    """CV analysis ko University / B2B cohort summary mein add/update karta hai."""
    role = cv_res.get("target_role", "Target Role")
    score = float(cv_res.get("match_percentage", 0.0))
    missing = list(cv_res.get("missing_skills", []) or [])
    student_label = f"CV Candidate ({role})"

    updated = False
    for s in st.session_state.cohort_students:
        if s["name"] == student_label:
            s["readiness"] = score
            s["missing"] = missing
            updated = True
            break

    if not updated:
        st.session_state.cohort_students.append({
            "name": student_label,
            "readiness": score,
            "missing": missing,
        })


# --------------------------------------------------
# 5. HEADER & SIDEBAR
# --------------------------------------------------

st.markdown("""
<div class="hero">
    <h1>🎓 SkillPath AI</h1>
    <p>Readiness Scores • Gap Diagnostics • Guided Action Plans • Opportunity Tracking</p>
    <p>Built to track skill progression and role readiness—not just generic chat.</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.title("🎓 SkillPath AI")
    st.caption("Product Workspace")
    st.divider()

    cv_active = st.session_state.get("cv_result")
    hist = st.session_state.get("score_history", [])
    saved_cnt = len(st.session_state.get("saved_jobs", []))
    applied_cnt = len(st.session_state.get("applied_jobs", []))

    st.markdown("### Progress Tracker")
    if cv_active:
        st.write(f"**Role:** {cv_active.get('target_role', 'N/A')}")
        st.write(f"**Current Readiness:** {cv_active.get('match_percentage', 0):.1f}%")
        if len(hist) >= 2:
            prev_s = hist[-2]["score"]
            curr_s = hist[-1]["score"]
            st.caption(f"Progression: {prev_s:.0f}% → {curr_s:.0f}%")
    else:
        st.caption("Analyze your CV to generate your Readiness Score.")

    st.write(f"**Saved Jobs:** {saved_cnt} | **Applied:** {applied_cnt}")
    st.divider()
    st.caption("Powered by RAG, LLMs & MCP")


# --------------------------------------------------
# 6. MAIN TABS (PHASE 1 + PHASE 2)
# --------------------------------------------------

tabs = st.tabs([
    "📄 CV Readiness & Gap",
    "🔎 Job & Internship Hunt",
    "⚡ Guided Career Actions",
    "🏫 University / B2B View",
])

cv_tab, job_tab, actions_tab, b2b_tab = tabs


# --------------------------------------------------
# 7. CV READINESS & SKILL GAP TAB
# --------------------------------------------------

with cv_tab:
    st.header("Job Readiness & Skill Gap")
    st.write(
        "Upload your CV and enter your target role to get your **Job Readiness Score**, "
        "**Skill Gap comparison**, and **ATS pass estimate**."
    )

    st.info(
        "Supported formats: PDF and DOCX. Processed in memory and not permanently stored."
    )

    uploaded_cv = st.file_uploader(
        "Upload your CV",
        type=["pdf", "docx"],
        key="cv_upload"
    )

    target_role = st.text_input(
        "Target career role",
        placeholder="e.g. Embedded Systems Intern or AI Intern"
    )

    consent = st.checkbox(
        "I consent to sending my CV text to the configured AI provider for skill analysis."
    )

    if st.button("✨ Calculate Readiness Score", type="primary", use_container_width=True):
        if uploaded_cv is None:
            st.warning("Please upload your CV first.")
        elif not target_role.strip():
            st.warning("Please enter a target career role.")
        elif not consent:
            st.warning("Please check the consent box before analyzing.")
        else:
            try:
                with st.spinner("Evaluating CV skills, role requirements, and readiness..."):
                    raw_res = analyze_cv_for_role(
                        uploaded_file=uploaded_cv,
                        target_role=target_role.strip()
                    )

                    extracted_skills = raw_res.get("extracted_skills", []) or []
                    required_skills = raw_res.get("required_skills", []) or []
                    if extracted_skills and required_skills:
                        cv_corpus = " ".join(str(s) for s in extracted_skills)
                        re_matched = [
                            req for req in required_skills
                            if is_skill_matched(str(req), cv_corpus)
                        ]
                        re_missing = [
                            req for req in required_skills
                            if req not in re_matched
                        ]
                        if len(re_matched) > raw_res.get("skills_matched", 0):
                            raw_res["matched_skills"] = re_matched
                            raw_res["missing_skills"] = re_missing
                            raw_res["skills_matched"] = len(re_matched)
                            raw_res["match_percentage"] = round(
                                (len(re_matched) / len(required_skills)) * 100, 1
                            )

                    st.session_state.cv_result = raw_res
                    st.session_state.score_history.append({
                        "timestamp": datetime.now().strftime("%H:%M:%S"),
                        "role": raw_res.get("target_role", target_role.strip()),
                        "score": float(raw_res.get("match_percentage", 0.0)),
                    })
                    record_student_in_cohort(raw_res)

                st.success("Readiness evaluation updated!")
            except Exception:
                st.session_state.cv_result = None
                st.error("Could not analyze this CV. Please check the file and try again.")

    result = st.session_state.cv_result

    if result:
        ats = compute_ats_estimate(result)
        have_list = result.get("matched_skills", []) or []
        miss_list = result.get("missing_skills", []) or []
        score_val = float(result.get("match_percentage", 0.0))

        st.divider()

        with st.container():
            st.markdown('<div class="readiness-card">', unsafe_allow_html=True)
            c_left, c_right = st.columns([2, 1])

            with c_left:
                st.caption(f"JOB READINESS SCORE • FOR {result.get('target_role', '').upper()}")
                st.markdown(
                    f'<div class="score-big">{score_val:.0f}% Ready</div>',
                    unsafe_allow_html=True
                )
                if miss_list:
                    top2 = " & ".join(str(x) for x in miss_list[:2])
                    st.write(f"Focus on **{top2}** next to boost your readiness score.")
                else:
                    st.write("Strong match against core role requirements.")

            with c_right:
                st.metric("ATS Estimate", f"{ats['score_out_of_10']}/10")
                st.caption(ats["reason"])

            st.markdown('</div>', unsafe_allow_html=True)

        # SkillPath Tracker (Before -> After progression)
        if len(st.session_state.score_history) >= 2:
            first_entry = st.session_state.score_history[0]
            latest_entry = st.session_state.score_history[-1]
            st.info(
                f"**SkillPath Tracker:** First Scan **{first_entry['score']:.0f}%** "
                f"→ Latest Scan **{latest_entry['score']:.0f}%** "
                f"({latest_entry['score'] - first_entry['score']:+.0f}% change)"
            )

        # Skill Gap Visual Bar (Green = Have, Red = Missing)
        st.subheader("📊 Skill Gap Overview")
        total_slots = max(1, len(have_list) + len(miss_list))
        have_pct = int(round((len(have_list) / total_slots) * 100))
        miss_pct = 100 - have_pct

        st.markdown(
            f"""
            <div style="display:flex; height:14px; border-radius:999px; overflow:hidden; margin-bottom:8px; background:#e5e7eb;">
                <div style="width:{have_pct}%; background:#10b981;" title="Skills You Have"></div>
                <div style="width:{miss_pct}%; background:#ef4444;" title="Missing Skills"></div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:13px;">
                <span style="color:#047857; font-weight:600;">🟢 You Have ({len(have_list)})</span>
                <span style="color:#b91c1c; font-weight:600;">🔴 Missing for Role ({len(miss_list)})</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_have, col_miss = st.columns(2)
        with col_have:
            st.markdown("**Skills You Have**")
            if have_list:
                for sk in have_list:
                    st.markdown(f'<span class="skill-have">✓ {sk}</span>', unsafe_allow_html=True)
            else:
                st.caption("No direct role matches yet.")

        with col_miss:
            st.markdown("**Missing Skills**")
            if miss_list:
                for sk in miss_list:
                    st.markdown(f'<span class="skill-miss">✕ {sk}</span>', unsafe_allow_html=True)
            else:
                st.caption("No missing skills identified.")

        with st.expander("View Extracted CV Skills & Role Requirements"):
            st.write("**Extracted from CV:**", result.get("extracted_skills", []))
            st.write("**Role Requirements:**", result.get("required_skills", []))


# --------------------------------------------------
# 8. JOB & INTERNSHIP HUNT TAB
# --------------------------------------------------

with job_tab:
    st.header("🔎 Find Your Next Opportunity")
    st.write("Targeted job & internship matching with clear reasons and status tracking.")

    filter_col, results_col = st.columns([1, 3], gap="large")

    with filter_col:
        st.subheader("⚙️ Filters")

        opportunity_types = st.multiselect(
            "Opportunity Type",
            ["Internship", "Full-time Job", "Part-time Job", "Hackathon"],
            default=["Internship", "Full-time Job"]
        )

        work_modes = st.multiselect(
            "Work Mode",
            ["Remote", "On-site", "Hybrid"],
            default=["Remote", "On-site", "Hybrid"]
        )

        location = st.text_input(
            "Location",
            placeholder="e.g. Islamabad, Pakistan"
        )

        min_match = st.slider(
            "Minimum Match %",
            min_value=0,
            max_value=100,
            value=0,
            step=5
        )

        skill_filter = st.text_input(
            "Focus skill (optional)",
            placeholder="e.g. Embedded C"
        )

        min_salary, max_salary = st.slider(
            "Stipend / Salary Range (PKR)",
            min_value=0,
            max_value=300000,
            value=(0, 100000),
            step=5000
        )

    with results_col:
        cv_result = st.session_state.get("cv_result")
        default_role = cv_result.get("target_role", "") if cv_result else ""

        search_query = st.text_input(
            "Role or opportunity search",
            value=default_role,
            placeholder="e.g. Embedded Systems Intern"
        )

        search_button = st.button("🔍 Search Opportunities", type="primary", use_container_width=True)

        if search_button:
            if not search_query.strip():
                st.warning("Please enter a target role or opportunity keyword.")
            else:
                # Keep search concise and focused on role + location/type/mode (no whole-CV dump)
                clean_role = search_query.strip()
                parts = [clean_role]
                if opportunity_types:
                    parts.append(" ".join(opportunity_types))
                if work_modes:
                    parts.append(" ".join(work_modes))
                if location.strip():
                    parts.append(location.strip())
                if skill_filter.strip():
                    parts.append(skill_filter.strip())

                final_query = " ".join(parts)

                try:
                    with st.spinner("Finding relevant opportunities..."):
                        st.session_state.job_search_results = product.search_web(final_query)
                    st.session_state.job_search_query = final_query
                    st.session_state.job_search_role_label = clean_role
                except Exception as e:
                    st.error("Unable to search opportunities right now.")
                    st.caption(str(e))

        raw_results = st.session_state.job_search_results

        if raw_results:
            scored = [
                score_opportunity(item=r, cv_result=cv_result, skill_filter_text=skill_filter)
                for r in raw_results
            ]

            filtered_results = filter_opportunities(
                scored_items=scored,
                min_match=min_match,
                min_salary=min_salary,
                max_salary=max_salary,
                cv_loaded=bool(cv_result),
            )

            role_shown = st.session_state.get("job_search_role_label") or "Selected Role"
            source_note = "Based on your CV" if cv_result else "General search"
            st.markdown(f"**Showing jobs for:** {role_shown} — *{source_note}*")
            st.caption(f"Displaying {len(filtered_results)} of {len(raw_results)} opportunities")

            for i, item in enumerate(filtered_results):
                title = item.get("title", "Untitled Opportunity")
                url = item.get("url", "")
                match_pct = item.get("match_score", 0.0)
                matched_sk = item.get("matched_skills", [])
                missing_sk = item.get("missing_skills_for_job", [])

                with st.container(border=True):
                    h1, h2 = st.columns([4, 1])
                    with h1:
                        st.subheader(title)
                        if url.startswith(("https://", "http://")):
                            st.markdown(f"[View Original Listing]({url})")
                    with h2:
                        st.markdown(
                            f'<div class="match-badge">{match_pct:.0f}% Match</div>',
                            unsafe_allow_html=True
                        )

                    st.write(item.get("content", "No description available."))

                    if matched_sk:
                        st.write(f"**Why this job:** Matches your {len(matched_sk)} skills: {', '.join(matched_sk[:4])}")
                    else:
                        st.write("**Why this job:** Aligned with your target role keywords.")

                    if missing_sk:
                        st.write(f"**Missing for this job:** {', '.join(missing_sk)}")

                    b1, b2, b3 = st.columns([1, 1, 2])
                    with b1:
                        if st.button("Save Job", key=f"save_btn_{i}", use_container_width=True):
                            st.session_state.pending_action = {
                                "action_type": "save_opportunity",
                                "summary": f"Save '{title}' to Saved Jobs.",
                                "args": {"title": title, "url": url, "match": f"{match_pct:.0f}%"}
                            }
                            st.rerun()

                    with b2:
                        if st.button("Applied", key=f"applied_btn_{i}", use_container_width=True):
                            if not any(x.get("title") == title for x in st.session_state.applied_jobs):
                                st.session_state.applied_jobs.append({
                                    "title": title,
                                    "url": url,
                                    "match": f"{match_pct:.0f}%",
                                    "date": datetime.now().strftime("%Y-%m-%d"),
                                })
                            st.toast(f"Marked '{title}' as Applied")
                            st.rerun()

                    with b3:
                        if st.button("View Roadmap to Get This Job", key=f"rm_btn_{i}", use_container_width=True):
                            st.session_state.focused_job_roadmap = {
                                "job_title": title,
                                "missing_skills": missing_sk or (cv_result.get("missing_skills", [])[:4] if cv_result else []),
                                "plan": build_14_day_plan(
                                    missing_sk or (cv_result.get("missing_skills", [])[:4] if cv_result else []),
                                    target_role=role_shown,
                                ),
                            }
                            st.rerun()

        else:
            st.info("Enter a role above and click **Search Opportunities**.")

        if st.session_state.focused_job_roadmap:
            f_rm = st.session_state.focused_job_roadmap
            st.divider()
            st.subheader(f"🗺️ Roadmap for: {f_rm['job_title']}")
            for step in f_rm["plan"]:
                st.write(f"**{step['days']} — {step['skill']}:** {step['task']}")

        if st.session_state.saved_jobs or st.session_state.applied_jobs:
            st.divider()
            s_col, a_col = st.columns(2)
            with s_col:
                st.subheader("📌 Saved Jobs")
                for j in st.session_state.saved_jobs:
                    st.write(f"- **{j.get('title')}** ({j.get('match', '')})")
            with a_col:
                st.subheader("✅ Applied Jobs")
                for j in st.session_state.applied_jobs:
                    st.write(f"- **{j.get('title')}** ({j.get('date', '')})")


# --------------------------------------------------
# 9. GUIDED CAREER ACTIONS TAB (3 BUTTONS ONLY)
# --------------------------------------------------

with actions_tab:
    st.header("Guided Career Actions")
    st.write("Select a structured action tailored to your CV and target role.")

    cv_ctx = st.session_state.get("cv_result")
    role_ctx = cv_ctx.get("target_role", "Target Role") if cv_ctx else "Target Role"
    missing_ctx = cv_ctx.get("missing_skills", []) if cv_ctx else []
    have_ctx = cv_ctx.get("matched_skills", []) if cv_ctx else []

    act1, act2, act3 = st.columns(3)

    with act1:
        if st.button("Make My 14-Day Learning Plan", type="primary", use_container_width=True):
            plan = build_14_day_plan(missing_ctx, target_role=role_ctx)
            st.session_state.guided_output = {
                "type": "plan",
                "role": role_ctx,
                "items": plan,
            }
            st.rerun()

    with act2:
        if st.button("Rewrite My CV for This Job", use_container_width=True):
            prompt = (
                f"Rewrite high-impact resume bullet points for the role '{role_ctx}'. "
                f"Existing strengths: {', '.join(have_ctx[:6]) or 'general technical skills'}. "
                f"Target gaps to address credibly: {', '.join(missing_ctx[:4]) or 'none'}. "
                f"Provide concrete before/after examples without fabricating experience."
            )
            with st.spinner("Generating role-aligned CV bullet rewrites..."):
                ans = product.answer(prompt, [])
            st.session_state.guided_output = {
                "type": "text",
                "title": f"CV Rewrite Suggestions — {role_ctx}",
                "body": ans.get("answer", ""),
            }
            st.rerun()

    with act3:
        if st.button("Prepare Me For Interview", use_container_width=True):
            prompt = (
                f"Create 6 targeted technical and behavioral interview questions for '{role_ctx}', "
                f"focusing on these skill gaps: {', '.join(missing_ctx[:4]) or 'core role skills'}. "
                f"Include what a strong answer should cover for each."
            )
            with st.spinner("Preparing role-specific interview questions..."):
                ans = product.answer(prompt, [])
            st.session_state.guided_output = {
                "type": "text",
                "title": f"Interview Prep — {role_ctx}",
                "body": ans.get("answer", ""),
            }
            st.rerun()

    g_out = st.session_state.get("guided_output")
    if g_out:
        st.divider()
        if g_out.get("type") == "plan":
            st.subheader(f"📅 14-Day Learning Plan — {g_out.get('role')}")
            for block in g_out.get("items", []):
                with st.container(border=True):
                    st.markdown(f"**{block['days']} • {block['skill']}**")
                    st.write(block["task"])
                    st.caption(f"Milestone: {block['milestone']}")
        else:
            st.subheader(g_out.get("title", "Guided Output"))
            st.markdown(g_out.get("body", ""))


# --------------------------------------------------
# 10. UNIVERSITY / B2B COHORT DASHBOARD
# --------------------------------------------------

with b2b_tab:
    st.header("University & Cohort Readiness Overview")
    st.write("Aggregate skill readiness and common gaps across students for faculty & career centers.")

    cohort = st.session_state.get("cohort_students", [])
    total_students = len(cohort)
    avg_readiness = (
        sum(float(s.get("readiness", 0.0)) for s in cohort) / total_students
        if total_students
        else 0.0
    )

    gap_counts = {}
    for s in cohort:
        for m in s.get("missing", []):
            gap_counts[m] = gap_counts.get(m, 0) + 1

    top_gap_skill = max(gap_counts, key=gap_counts.get) if gap_counts else "N/A"
    top_gap_count = gap_counts.get(top_gap_skill, 0)

    if total_students and gap_counts:
        st.info(
            f"**Cohort Summary:** {total_students} students, "
            f"{top_gap_count} are missing **{top_gap_skill}**, "
            f"Average Readiness: **{avg_readiness:.0f}%**"
        )

    m1, m2, m3 = st.columns(3)
    m1.metric("Tracked Students", total_students)
    m2.metric("Average Readiness", f"{avg_readiness:.0f}%")
    m3.metric("Top Skill Gap", f"{top_gap_skill} ({top_gap_count})")

    if gap_counts:
        st.subheader("Top Missing Skills Across Cohort")
        for skill_name, cnt in sorted(gap_counts.items(), key=lambda x: x[1], reverse=True):
            st.write(f"- **{skill_name}:** missing in {cnt}/{total_students} students")


# --------------------------------------------------
# 11. MCP HUMAN CONFIRMATION GATE
# --------------------------------------------------

if st.session_state.pending_action:
    st.divider()
    st.subheader("🔐 Confirm Action")
    action = st.session_state.pending_action
    st.warning("Action requires your confirmation before execution.")
    st.write(action.get("summary", ""))
    for k, v in action.get("args", {}).items():
        st.write(f"**{k.capitalize()}:** {v}")

    c_yes, c_no = st.columns(2)
    with c_yes:
        if st.button("✅ Confirm", type="primary", use_container_width=True):
            try:
                with st.spinner("Executing confirmed action..."):
                    product.execute_action(action)
                if action.get("action_type") == "save_opportunity":
                    args = action.get("args", {})
                    if not any(x.get("title") == args.get("title") for x in st.session_state.saved_jobs):
                        st.session_state.saved_jobs.append(args)
                st.session_state.pending_action = None
                st.session_state.action_notice = "Action confirmed and saved."
                st.rerun()
            except Exception:
                st.error("Could not complete action. Please try again.")
    with c_no:
        if st.button("❌ Cancel", use_container_width=True):
            st.session_state.pending_action = None
            st.session_state.action_notice = "Action cancelled."
            st.rerun()

if st.session_state.action_notice:
    st.success(st.session_state.action_notice)
    st.session_state.action_notice = None
