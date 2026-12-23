import streamlit as st
import sys
import os
import io
import csv
import re
from datetime import datetime
import time

LOG_FILE = "feedback_log.csv"

MASKS = [
    (r"\b\d{5}-\d{7}-\d\b", "[CNIC]"),
    (r"(?:\+92[- ]?|\b0)3\d{2}[- ]?\d{7}\b", "[PHONE]"),
    (r"\b[\w.+]+@[\w-]+(?:\.[\w-]+)+\b", "[EMAIL]"),
]

def mask_pii(text: str) -> str:
    for pat, tag in MASKS:
        text = re.sub(pat, tag, text)
    return text

def log_event(kind: str, question: str = "", reply: str = "", extra: str = ""):
    new_file = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["time", "kind", "question", "reply", "extra"])
        w.writerow([
            datetime.now().isoformat(timespec="seconds"),
            kind,
            mask_pii(question),
            mask_pii(reply[:300]),
            extra,
        ])

# ==================================================
# 1. PAGE CONFIG
# ==================================================
st.set_page_config(
    page_title="SkillPath AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================================================
# 2. GLOBAL CSS
# ==================================================
st.markdown("""
<style>
    .block-container {
        padding-top: 4.2rem;
        padding-bottom: 3rem;
        max-width: 1180px;
    }
    header[data-testid="stHeader"] { background: transparent; }

    .top-banner {
        padding: 24px 28px;
        border-radius: 18px;
        background: linear-gradient(125deg, #1e1b4b 0%, #312e81 55%, #4338ca 100%);
        color: #ffffff;
        margin-bottom: 20px;
    }
    .top-banner h1 { color: #fff; margin: 0 0 6px 0; font-size: 32px; }
    .top-banner p { color: #e0e7ff; margin: 0; font-size: 15px; }

    .diff-strip {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 12px;
        margin-bottom: 20px;
    }
    .diff-box {
        padding: 14px 16px;
        border-radius: 14px;
        border: 1px solid rgba(99, 102, 241, 0.25);
        background: rgba(99, 102, 241, 0.05);
    }
    .diff-title { font-weight: 700; font-size: 14px; color: #312e81; margin-bottom: 4px; }
    .diff-desc { font-size: 13px; color: #4b5563; line-height: 1.35; }

    .score-num { font-size: 44px; font-weight: 800; color: #312e81; line-height: 1.05; }

    .pill-have {
        display: inline-block; padding: 6px 12px; margin: 4px 4px 4px 0;
        border-radius: 999px; background: rgba(16, 185, 129, 0.14);
        color: #065f46; font-size: 13px; font-weight: 600;
    }
    .pill-miss {
        display: inline-block; padding: 6px 12px; margin: 4px 4px 4px 0;
        border-radius: 999px; background: rgba(239, 68, 68, 0.13);
        color: #991b1b; font-size: 13px; font-weight: 600;
    }
    .fit-pill {
        display: inline-block; padding: 6px 14px; border-radius: 999px;
        background: rgba(16, 185, 129, 0.15); color: #047857;
        font-weight: 700; font-size: 14px;
    }
    .dash-card {
        padding: 18px; border-radius: 16px;
        border: 1px solid rgba(99,102,241,0.22); background: #fff;
        text-align: center; box-shadow: 0 2px 8px rgba(0,0,0,0.03);
    }
    .dash-card h4 { margin: 6px 0 4px 0; color: #312e81; }
    .dash-card p { margin: 0; font-size: 13px; color: #6b7280; }

    .top-header-row {
        display: flex; align-items: center; justify-content: space-between;
        padding: 6px 0 14px 0;
        border-bottom: 1px solid rgba(128,128,128,0.16);
        margin-bottom: 14px;
    }
    .brand-title { font-size: 22px; font-weight: 800; color: #312e81; }

    [data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,0.22);
        padding: 14px; border-radius: 12px; background: #fff;
    }
</style>
""", unsafe_allow_html=True)

# ==================================================
# 3. SESSION STATE
# ==================================================
defaults = {
    "logged_in": False,
    "role": "Student",
    "user_name": " ",
    "username": " ",
    "cohort": "Fall 2026",
    "cv_result": None,
    "score_history": [],
    "simulated_completed": [],
    "ready_proofs": set(),
    "job_search_results": [],
    "job_search_role": "",
    "pipeline_jobs": [],
    "focused_job_roadmap": None,
    "guided_result": None,
    "chat_history": [],
    "pending_action": None,
    "action_notice": None,
    "custom_match_result": None,
    "cohort_records": [
        {
            "candidate": "Demo Student 1",
            "role": "AI Intern",
            "readiness": 62.0,
            "top_gap": "SQL",
            "skills": ["Python", "SQL"],
        },
        {
            "candidate": "Demo Student 2",
            "role": "Software Engineer",
            "readiness": 74.0,
            "top_gap": "Docker",
            "skills": ["Python", "Git"],
        },
        {
            "candidate": "Demo Student 3",
            "role": "Data Scientist",
            "readiness": 91.0,
            "top_gap": "MLOps",
            "skills": ["Python", "PyTorch", "SQL"],
        },
        {
            "candidate": "Demo Student 4",
            "role": "Data Analyst",
            "readiness": 68.0,
            "top_gap": "SQL",
            "skills": ["Python", "Excel"],
        },
    ],
}

for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ==================================================
# 4. IMPORTS
# ==================================================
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
        simulate_readiness_with_gains,
        compare_target_roles,
        build_portfolio_proof_specs,
        build_readiness_report_markdown,
        is_skill_matched,
    )
except ImportError:
    st.error("Missing `career_engine.py` in the repository root.")
    st.stop()

# ==================================================
# 5. HEADER + LOGIN
# ==================================================
st.markdown("""
<div class="top-header-row">
    <div class="brand-title">🎓 SkillPath AI</div>
</div>
""", unsafe_allow_html=True)

ctrl_left, ctrl_mid, ctrl_right = st.columns([4, 2, 2])
with ctrl_mid:
    if st.session_state.logged_in:
        role_choice = st.selectbox(
            "View as",
            ["Student", "University / Career Office"],
            index=0 if st.session_state.role == "Student" else 1,
            key="role_selector",
            label_visibility="collapsed",
        )
        st.session_state.role = "Student" if "Student" in role_choice else "University"

with ctrl_right:
    if st.session_state.logged_in:
        u1, u2 = st.columns([1, 1])
        u1.markdown(f"👤 **{st.session_state.user_name}**")
        if u2.button("Log out", use_container_width=True):
            st.session_state.logged_in = False
            st.rerun()
    else:
        if st.button("Login", use_container_width=True):
            st.session_state.logged_in = True
            st.rerun()

if not st.session_state.logged_in:
    st.title("Login to SkillPath AI")
    st.caption("Structured Career Workspace — Students & University Career Offices")
    with st.form("login_form"):
        username = st.text_input("Username", placeholder="e.g. Mahum Junaid")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        role = st.selectbox("Account type", ["Student", "University / Career Office"])
        submitted = st.form_submit_button("Sign in")
        if submitted:
            if not username.strip():
                st.warning("Please enter a username.")
            else:
                st.session_state.logged_in = True
                st.session_state.role = "Student" if role == "Student" else "University"
                st.session_state.username = username.strip()
                st.session_state.user_name = username.strip()
                st.rerun()
    st.stop()
# ==================================================
# 6. HELPERS
# ==================================================

def upsert_pipeline_job(title: str, url: str, match_str: str, status: str):
    for j in st.session_state.pipeline_jobs:
        if j.get("title") == title:
            j["status"] = status
            if match_str: j["match"] = match_str
            if url: j["url"] = url
            return
    st.session_state.pipeline_jobs.append({
        "title": title, "url": url, "match": match_str or "N/A",
        "status": status, "updated": datetime.now().strftime("%Y-%m-%d"),
    })

def sync_cohort_record(cv_res: dict):
    role_val = cv_res.get("target_role", "Target Role")
    score_val = float(cv_res.get("match_percentage", 0.0))
    missing_list = list(cv_res.get("missing_skills", []) or [])
    top_gap_val = missing_list[0] if missing_list else "None"
    skills_list = list(cv_res.get("extracted_skills", []) or [])
    label = st.session_state.user_name

    cleaned = []
    for rec in st.session_state.cohort_records:
        cand = rec.get("candidate", "")
        if cand.startswith("Current CV (") and cand != label:
            continue
        if cand == label:
            rec.update({
                "readiness": score_val,
                "top_gap": top_gap_val,
                "role": role_val,
                "skills": skills_list,
            })
            cleaned.append(rec)
        else:
            cleaned.append(rec)

    if not any(r["candidate"] == label for r in cleaned):
        cleaned.append({
            "candidate": label,
            "role": role_val,
            "readiness": score_val,
            "top_gap": top_gap_val,
            "skills": skills_list,
        })

    st.session_state.cohort_records = cleaned

def clean_job_text(text: str, limit: int = 320) -> str:
    if not text:
        return "No description available."
    cleaned = re.sub(r"(?im)^(company logo|home\s*/\s*jobs.*)$", "", text)
    cleaned = re.sub(r"\n{2,}", "\n", cleaned).strip()
    if len(cleaned) > limit:
        cleaned = cleaned[:limit].rsplit(" ", 1)[0] + "…"
    return cleaned

DELIVERABLE_OVERRIDES = {
    "c/c++": "Build a bare-metal C/C++ firmware that blinks an LED at 1 Hz and logs over UART.",
    "assembly": "Write an AVR/ARM assembly routine to toggle a GPIO pin and report instruction cycle count.",
    "firmware": "Implement a bare-metal UART/GPIO driver with error handling and unit tests.",
    "microcontroller architecture": "Create a memory-map + peripheral block diagram for ARM Cortex-M / AVR and present trade-offs.",
    "hardware-software": "Interface a sensor over I2C/SPI and document timing + debug traces.",
    "fpga": "Write a VHDL/Verilog UART transmitter and simulate waveform in ModelSim/Vivado.",
}


def best_deliverable(skill: str, fallback: str) -> str:
    s = (skill or "").lower()
    for k, v in DELIVERABLE_OVERRIDES.items():
        if k in s:
            return v
    return fallback


def enrich_plan(plan, role_ctx, student_name=" "):
    enriched = []
    for idx, item in enumerate(plan or []):
        skill = item.get("skill", "Skill")
        days = item.get("days", f"Phase {idx + 1}")
        task = item.get("task", "")
        short_skill = skill.split("(")[0].strip()
        enriched.append({
            "days": days,
            "skill": skill,
            "task": task,
            "project_title": f"{student_name}'s {short_skill} mini-project",
            "deliverable": best_deliverable(
                skill,
                task or f"Build and document a focused {skill} deliverable aligned with {role_ctx}.",
            ),
            "proof": f"You can demonstrate {short_skill} in a real portfolio project.",
            "badge": f"Phase {idx + 1}",
        })
    return enriched


def render_gamified_roadmap(plan, role_ctx, student_name=" ", key_prefix="main"):
    st.markdown(f"### 🚀 Your 14-Day {role_ctx.title()} Roadmap")
    st.caption("CV-linked plan with real deliverables you can show employers.")
    enriched = enrich_plan(plan, role_ctx, student_name)

    done_key = f"roadmap_done_{key_prefix}_{role_ctx}"
    done_items = st.session_state.get(done_key, set())
    total = max(1, len(enriched))
    done_count = len(done_items)
    pct = int((done_count / total) * 100)

    c1, c2 = st.columns([3, 1])
    with c1:
        st.progress(pct / 100)
        st.caption(f"{done_count} of {total} phases complete • {pct}%")
    with c2:
        st.metric("XP", done_count * 25)

    for idx, item in enumerate(enriched):
        with st.container(border=True):
            top_l, top_r = st.columns([4, 1])
            with top_l:
                st.markdown(f"#### 📅 {item['days']} — {item['skill']}")
                st.markdown(f"**Project:** {item['project_title']}")
                st.markdown(f"**Deliverable:** {item['deliverable']}")
                st.markdown(f"**What you'll prove:** {item['proof']}")
            with top_r:
                st.markdown(
                    f"<span class='fit-pill'>{item['badge']}</span>",
                    unsafe_allow_html=True,
                )
                checked = st.checkbox(
                    "Done",
                    value=(idx in done_items),
                    key=f"{done_key}_{idx}",
                )
                if checked:
                    done_items.add(idx)
                else:
                    done_items.discard(idx)

    if st.session_state.get(done_key) != done_items:
        st.session_state[done_key] = done_items
        st.rerun()

    plan_md = "\n".join(
        f"**{it['days']} — {it['skill']}**\n"
        f"- Project: {it['project_title']}\n"
        f"- Deliverable: {it['deliverable']}\n"
        f"- Proof: {it['proof']}\n"
        for it in enriched
    )
    st.download_button(
        "📥 Download Full 14-Day Plan",
        data=plan_md,
        file_name=f"skillpath_14_day_plan_{role_ctx.replace(' ', '_')}.md",
        mime="text/markdown",
        use_container_width=True,
        key=f"dl_plan_{key_prefix}_{role_ctx}",   # <-- unique key
    )
# ==================================================
# 7. UNIVERSITY DASHBOARD
# ==================================================
if st.session_state.role == "University":
    st.markdown("""
    <div class="top-banner" style="background: linear-gradient(125deg,#0f172a 0%,#1e3a8a 55%,#6d28d9 100%);">
        <h1>🏫 University Career Office</h1>
        <p>Placement & Skills Analytics • Cohort Readiness • Missing Skills Heatmap</p>
    </div>
    """, unsafe_allow_html=True)

    with st.expander("📤 Upload Cohort CSV (optional)", expanded=False):
        st.caption("CSV columns: candidate, role, readiness, top_gap, skills (optional, semicolon-separated)")
        up = st.file_uploader("Upload cohort CSV", type=["csv"], key="cohort_csv")
        if up is not None:
            try:
                df_text = up.getvalue().decode("utf-8")
                reader = csv.DictReader(io.StringIO(df_text))
                loaded = []
                for row in reader:
                    raw_skills = row.get("skills", "")
                    skills_list = [s.strip() for s in re.split(r"[;|]", raw_skills) if s.strip()] if raw_skills else []
                    loaded.append({
                        "candidate": row.get("candidate", "Unknown"),
                        "role": row.get("role", "Unknown"),
                        "readiness": float(row.get("readiness", 0) or 0),
                        "top_gap": row.get("top_gap", "None"),
                        "skills": skills_list,
                    })
                if loaded:
                    st.session_state.cohort_records = loaded
                    st.success(f"Loaded {len(loaded)} students from CSV.")
            except Exception as e:
                st.error(f"Could not parse CSV: {e}")

    recs = st.session_state.get("cohort_records", [])
    avg_r = sum(float(r.get("readiness", 0.0)) for r in recs) / max(1, len(recs))
    job_ready = sum(1 for r in recs if float(r.get("readiness", 0.0)) >= 70)

    k1, k2, k3 = st.columns(3)
    k1.metric("Students Onboarded", len(recs), "+24% vs last term")
    k2.metric("Average Readiness", f"{avg_r:.0f}%", "+12% vs last term")
    k3.metric("Job-Ready Students", f"{job_ready}")

    st.divider()
    st.subheader("🔥 Most Missing Skills (Cohort-wide)")
    gap_counts = {}
    for r in recs:
        gap = r.get("top_gap", "None")
        gap_counts[gap] = gap_counts.get(gap, 0) + 1

    if gap_counts:
        total = sum(gap_counts.values())
        for gap, cnt in sorted(gap_counts.items(), key=lambda x: -x[1]):
            pct = int((cnt / total) * 100)
            st.write(f"**{gap}** — {pct}% of cohort")
            st.progress(pct / 100)
    else:
        st.info("No cohort records yet.")

    st.divider()
    st.subheader("🎓 Student Readiness Table")
    if recs:
        display_rows = []
        for r in recs:
            ready = float(r.get("readiness", 0.0)) >= 70
            display_rows.append({
                "Candidate": r.get("candidate", ""),
                "Role": r.get("role", ""),
                "Readiness": f"{float(r.get('readiness', 0)):.0f}%",
                "Top Gap": r.get("top_gap", ""),
                "Status": "✅ Job-Ready" if ready else "⚠️ Needs Training",
            })
        st.dataframe(display_rows, use_container_width=True)
    else:
        st.info("No students in cohort yet. Upload a CSV above.")

    st.divider()
    st.subheader("🏆 Rank Candidates Against Custom Post")
    custom_post_reqs = st.text_area(
        "Paste Company / Research Post Requirements",
        placeholder="e.g. Python, PyTorch, Git, ROS 2, Linux, C++",
        key="uni_custom_reqs",
    )

    if custom_post_reqs.strip() and recs:
        reqs = [r.strip() for r in re.split(r"[,\n;]+", custom_post_reqs) if r.strip()]
        ranked = []
        for rec in recs:
            skills_list = rec.get("skills") or []
            corpus = " ".join(str(s) for s in skills_list).lower()
            if not corpus:
                corpus = str(rec.get("top_gap", "")).lower()

            hits, misses = [], []
            for req in reqs:
                if req.lower() in corpus or is_skill_matched(req, corpus):
                    hits.append(req)
                else:
                    misses.append(req)

            score = round((len(hits) / max(1, len(reqs))) * 100, 1)
            ranked.append({
                "Candidate": rec["candidate"],
                "Role": rec["role"],
                "Post Match %": f"{score:.0f}%",
                "Readiness": f"{float(rec['readiness']):.0f}%",
                "Missing from Post": ", ".join(misses[:3]) or "None",
            })
        ranked = sorted(
            ranked,
            key=lambda x: float(x["Post Match %"].replace("%", "")),
            reverse=True,
        )
        st.dataframe(ranked, use_container_width=True)

    if recs:
        csv_buf = io.StringIO()
        writer = csv.DictWriter(
            csv_buf,
            fieldnames=["candidate", "role", "readiness", "top_gap"],
        )
        writer.writeheader()
        writer.writerows([
            {k: r.get(k, "") for k in ["candidate", "role", "readiness", "top_gap"]}
            for r in recs
        ])
        st.download_button(
            label="📥 Download Placement Report (CSV)",
            data=csv_buf.getvalue(),
            file_name="skillpath_cohort_summary.csv",
            mime="text/csv",
            use_container_width=True,
            key="uni_dl_csv",
        )
    st.stop()

# ==================================================
# 8. STUDENT BANNER + STRIP
# ==================================================
st.markdown("""
<div class="top-banner">
    <h1>🎓 SkillPath AI</h1>
    <p>Role Fit Scoring • Live Gap Simulator • Portfolio Proof Builder • Application Pipeline</p>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<div class="diff-strip">
    <div class="diff-box">
        <div class="diff-title">1. Role Comparison & Gap Simulator</div>
        <div class="diff-desc">Compare readiness across roles and preview how closing specific skill gaps raises your score.</div>
    </div>
    <div class="diff-box">
        <div class="diff-title">2. Portfolio Proof & Bullet Builder</div>
        <div class="diff-desc">Turns missing skills into mini-project briefs, metrics, and resume bullet drafts—not vague chat advice.</div>
    </div>
    <div class="diff-box">
        <div class="diff-title">3. Pipeline Status & Exportable Report</div>
        <div class="diff-desc">Tracks Saved, Applied, and Prep Done opportunities alongside a downloadable readiness report.</div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==================================================
# 9. SIDEBAR
# ==================================================
with st.sidebar:
    st.title("🎓 SkillPath AI")
    st.caption("Structured Career Workspace")
    st.divider()
    cv_cur = st.session_state.get("cv_result")
    hist = st.session_state.get("score_history", [])
    pipe = st.session_state.get("pipeline_jobs", [])
    proof_cnt = len(st.session_state.get("ready_proofs", set()))

    if cv_cur:
        st.markdown(f"**Target Role:** {cv_cur.get('target_role', '')}")
        st.markdown(f"**Baseline Score:** {float(cv_cur.get('match_percentage', 0)):.0f}%")
        if len(hist) >= 2:
            st.caption(f"Score Trend: {hist[0]['score']:.0f}% → {hist[-1]['score']:.0f}%")
    else:
        st.caption("Upload a CV to start your readiness score.")

    st.divider()
    st.write(f"**Pipeline Jobs:** {len(pipe)}")
    st.write(f"**Portfolio Proofs Ready:** {proof_cnt}")

    if cv_cur:
        sim_preview = simulate_readiness_with_gains(cv_cur, st.session_state.get("simulated_completed", []))
        report_md = build_readiness_report_markdown(
            cv_result=cv_cur, sim_data=sim_preview,
            pipeline_jobs=pipe, ready_proof_count=proof_cnt,
        )
        st.divider()
        st.download_button(
            label="📥 Download Readiness Report",
            data=report_md, file_name="skillpath_readiness_report.md",
            mime="text/markdown", use_container_width=True,
            key="dl_readiness_report",
        )

# ==================================================
# 10. STUDENT HOME
# ==================================================
cv_home = st.session_state.get("cv_result")
if cv_home:
    st.markdown(f"## Welcome back, {st.session_state.user_name} 👋")
    st.caption("Let's continue building your career.")
    score_now = float(cv_home.get("match_percentage", 0.0))
    miss_now = cv_home.get("missing_skills", []) or []

    hc1, hc2, hc3 = st.columns([2, 1, 1])
    with hc1:
        with st.container(border=True):
            st.markdown(f"### Your Job Readiness: **{score_now:.0f}%**")
            st.progress(min(score_now / 100.0, 1.0))
            st.caption(f"🎯 {len(miss_now)} skills missing for {cv_home.get('target_role', 'target role')}")
    with hc2:
        st.markdown('<div class="dash-card"><div style="font-size:26px;">📄</div><h4>CV Analyzer</h4><p>Check & improve</p></div>', unsafe_allow_html=True)
    with hc3:
        st.markdown('<div class="dash-card"><div style="font-size:26px;">🧭</div><h4>Learning Plan</h4><p>Personalized path</p></div>', unsafe_allow_html=True)
    st.divider()

##helper fun
def clean_chat_citations(answer):
    """Remove raw citation markers from displayed answers."""
    answer = re.sub(r"【\d+†source】", "", answer)
    answer = re.sub(r"\s{2,}", " ", answer)
    return answer.strip()

# ==================================================
# 11. TABS
# ==================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Readiness & Role Fit",
    "🛠️ Portfolio Proof Builder",
    "🔎 Job & Pipeline Tracker",
    "🏫 Cohort & Export",
    "💬 Career Chat",
])

# ---------------- TAB 1 ----------------
with tab1:
    st.header("Job Readiness, Gap Simulator & Role Comparison")
    uploaded_cv = st.file_uploader("Upload CV (PDF or DOCX)", type=["pdf", "docx"], key="cv_file")
    target_role = st.text_input("Primary Target Role", placeholder="e.g. Embedded Systems Intern or AI Engineer")
    consent = st.checkbox("I consent to sending my CV text to the configured AI provider for analysis.")

    if st.button("✨ Analyze CV & Calculate Readiness", type="primary", use_container_width=True):
        if uploaded_cv is None:
            st.warning("Please upload your CV first.")
        elif not target_role.strip():
            st.warning("Please enter a target role.")
        elif not consent:
            st.warning("Please provide consent first.")
        else:
            try:
                with st.spinner("Evaluating CV skills, role requirements, and readiness..."):
                    raw_res = analyze_cv_for_role(
                        uploaded_file=uploaded_cv,
                        target_role=target_role.strip(),
                    )
                    extracted = raw_res.get("extracted_skills", []) or []
                    required = raw_res.get("required_skills", []) or []
                    if extracted and required:
                        corpus = " ".join(str(s) for s in extracted)
                        re_matched = [r for r in required if is_skill_matched(str(r), corpus)]
                        re_missing = [r for r in required if r not in re_matched]
                        if len(re_matched) > raw_res.get("skills_matched", 0):
                            raw_res["matched_skills"] = re_matched
                            raw_res["missing_skills"] = re_missing
                            raw_res["skills_matched"] = len(re_matched)
                            raw_res["match_percentage"] = round(
                                (len(re_matched) / len(required)) * 100, 1
                            )
                    st.session_state.cv_result = raw_res
                    st.session_state.simulated_completed = []
                    st.session_state.score_history.append({
                        "time": datetime.now().strftime("%H:%M"),
                        "role": raw_res.get("target_role", target_role.strip()),
                        "score": float(raw_res.get("match_percentage", 0.0)),
                    })
                    sync_cohort_record(raw_res)
                st.success("Readiness evaluation updated!")
                st.rerun()
            except Exception as e:
                st.session_state.cv_result = None
                st.error(f"CV analysis failed: {type(e).__name__} — {e}")

    res = st.session_state.get("cv_result")
    if res:
        base_miss = list(res.get("missing_skills", []) or [])
        base_score = float(res.get("match_percentage", 0.0))
        st.divider()
        st.subheader("🎛️ Live Gap Simulator")
        selected_sim = st.multiselect(
            "Select missing skills to simulate closing",
            options=base_miss,
            default=[s for s in st.session_state.simulated_completed if s in base_miss],
            key="sim_multiselect",
        )
        st.session_state.simulated_completed = selected_sim
        sim_data = simulate_readiness_with_gains(res, selected_sim)
        proj_score = sim_data["score"]
        have_skills = sim_data["have_list"]
        rem_missing = sim_data["missing_after"]

        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 1, 1])
            with c1:
                st.caption(f"READINESS FOR {res.get('target_role', '').upper()}")
                if selected_sim:
                    st.markdown(
                        f'<div class="score-num">{base_score:.0f}% → {proj_score:.0f}%</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div class="score-num">{base_score:.0f}% Ready</div>',
                        unsafe_allow_html=True,
                    )
                st.write(sim_data["reason"])
            with c2:
                st.metric("ATS Estimate", f"{sim_data['ats_10']}/10")
                st.caption("Role keyword alignment")
            with c3:
                st.metric(
                    "Skills Covered",
                    f"{len(have_skills)}/{max(1, len(have_skills) + len(rem_missing))}",
                )
                st.caption("Including simulated gaps")

        total_bar = max(1, len(have_skills) + len(rem_missing))
        green_pct = int(round((len(have_skills) / total_bar) * 100))
        red_pct = 100 - green_pct
        st.markdown(
            f"""
            <div style="display:flex; height:14px; border-radius:999px; overflow:hidden; margin-bottom:8px; background:#e5e7eb;">
                <div style="width:{green_pct}%; background:#10b981;"></div>
                <div style="width:{red_pct}%; background:#ef4444;"></div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:13px; margin-bottom:14px;">
                <span style="color:#047857; font-weight:700;">🟢 You Have ({len(have_skills)})</span>
                <span style="color:#b91c1c; font-weight:700;">🔴 Remaining Gap ({len(rem_missing)})</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_h, col_m = st.columns(2)
        with col_h:
            st.markdown("**Skills You Have**")
            if have_skills:
                for sk in have_skills:
                    st.markdown(f'<span class="pill-have">✓ {sk}</span>', unsafe_allow_html=True)
            else:
                st.caption("None yet.")
        with col_m:
            st.markdown("**Missing Skills**")
            if rem_missing:
                for sk in rem_missing:
                    st.markdown(f'<span class="pill-miss">✕ {sk}</span>', unsafe_allow_html=True)
            else:
                st.caption("No missing skills left in simulation.")

    # ---------------- CUSTOM POST MATCHER ----------------
    st.divider()
    st.markdown("#### 🎯 Custom Job / Post Matcher (University / Company Requirements)")
    st.caption("Paste specific requirements from a job post or research opening. We'll score your CV against them.")

    custom_req = st.text_area(
        "Custom Requirements (comma or line-separated)",
        placeholder="e.g. Minimum 3.2 CGPA, Python, PyTorch, Git, 1 project, ROS 2, Linux, C++",
        key="custom_req_input",
    )

    if st.button("📊 Check Eligibility Against Custom Post", use_container_width=True):
        if not st.session_state.get("cv_result"):
            st.warning("Please analyze your CV above first.")
        elif not custom_req.strip():
            st.warning("Please enter at least one requirement.")
        else:
            req_list = [r.strip() for r in re.split(r"[,\n;]+", custom_req) if r.strip()]
            cv_res = st.session_state.cv_result
            extracted = cv_res.get("extracted_skills", []) or []
            corpus = " ".join(str(s) for s in extracted).lower()

            matched = []
            missing = []
            for req in req_list:
                if "cgpa" in req.lower():
                    matched.append(f"{req} (verify manually)")
                elif is_skill_matched(req, corpus):
                    matched.append(req)
                else:
                    missing.append(req)

            pct = round((len(matched) / max(1, len(req_list))) * 100, 1)
            if pct >= 80:
                status = "✅ Eligible"
            elif pct >= 50:
                status = "⚠️ Partial"
            else:
                status = "❌ Not Yet Ready"

            st.session_state.custom_match_result = {
                "total": len(req_list),
                "matched": matched,
                "missing": missing,
                "pct": pct,
                "status": status,
            }

    cm = st.session_state.get("custom_match_result")
    if cm:
        st.subheader("📋 Custom Post Eligibility Result")
        c1, c2, c3 = st.columns(3)
        c1.metric("Match Score", f"{cm['pct']:.0f}%")
        c2.metric("Requirements Met", f"{len(cm['matched'])}/{cm['total']}")
        c3.metric("Status", cm["status"])

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**✅ Matched Requirements**")
            for m in cm["matched"]:
                st.markdown(f'<span class="pill-have">✓ {m}</span>', unsafe_allow_html=True)
        with col2:
            st.markdown("**❌ Missing Requirements**")
            for m in cm["missing"]:
                st.markdown(f'<span class="pill-miss">✕ {m}</span>', unsafe_allow_html=True)

    if res:
        st.divider()
        st.subheader("🧭 Multi-Role Readiness Comparison")
        extra_roles = st.text_input(
            "Compare additional roles (comma-separated, optional)",
            placeholder="e.g. Robotics Intern, Product Analyst",
        )
        role_rows = compare_target_roles(res, extra_roles_text=extra_roles)
        if role_rows:
            st.dataframe(role_rows, use_container_width=True)
# ---------------- TAB 2 ----------------
with tab2:
    st.header("Portfolio Proof & Resume Bullet Builder")
    st.write("Convert missing skills into concrete mini-projects, metrics, and draft resume bullets.")

    cv_cur = st.session_state.get("cv_result")
    role_ctx = cv_cur.get("target_role", "Target Role") if cv_cur else "Target Role"
    miss_ctx = list(cv_cur.get("missing_skills", []) or []) if cv_cur else []

    if not cv_cur:
        st.info("Analyze your CV in Tab 1 first to generate personalized proof briefs from your skill gaps.")
    else:
        proof_specs = build_portfolio_proof_specs(miss_ctx, target_role=role_ctx)
        st.caption(f"Target Role: **{role_ctx}** • Showing actionable proof specs for top missing skills.")
        for spec in proof_specs:
            p_id = spec["id"]
            is_ready = p_id in st.session_state.ready_proofs
            with st.expander(f"🛠️ Skill Gap: {spec['skill']}", expanded=False):
                top_a, top_b = st.columns([3, 1])
                with top_a: st.subheader(f"Skill Gap: {spec['skill']}")
                with top_b:
                    checked = st.checkbox("Proof Ready", value=is_ready, key=f"chk_{p_id}")
                    if checked: st.session_state.ready_proofs.add(p_id)
                    else: st.session_state.ready_proofs.discard(p_id)
                st.write(f"**Mini-Project Brief:** {spec['project_brief']}")
                st.write(f"**Success Metric:** {spec['metric_target']}")
                st.code(spec["cv_bullet_draft"], language="text")

        st.divider()
        st.subheader("Targeted Role Prep (14-Day Plan / CV Rewrite / Interview Qs)")
        a1, a2, a3 = st.columns(3)

        with a1:
            if st.button("Generate 14-Day Plan", type="primary", use_container_width=True):
                try:
                    raw_plan = build_14_day_plan(miss_ctx, target_role=role_ctx)
                    st.session_state.guided_result = {"kind": "plan", "role": role_ctx, "plan": raw_plan}
                except Exception as e:
                    st.session_state.guided_result = {"kind": "error", "content": f"Could not build 14-day plan: {e}"}

        with a2:
            if st.button("Generate CV Bullet Rewrite", use_container_width=True):
                q = (f"Rewrite resume bullets for '{role_ctx}' using strengths "
                     f"{', '.join((cv_cur.get('matched_skills') or [])[:5]) or 'core skills'} "
                     f"and addressing gaps {', '.join(miss_ctx[:4]) or 'none'}.")
                try:
                    with st.spinner("Generating tailored CV bullets..."):
                        out = product.answer(q, [])
                    st.session_state.guided_result = {
                        "kind": "text", "title": f"Tailored CV Bullets — {role_ctx}",
                        "content": out.get("answer", "No response generated."),
                    }
                except Exception as e:
                    st.session_state.guided_result = {"kind": "error", "content": f"CV rewrite failed: {e}"}

        with a3:
            if st.button("Generate Interview Questions", use_container_width=True):
                q = (f"List 6 role-focused interview questions for '{role_ctx}' covering "
                     f"{', '.join(miss_ctx[:4]) or 'core role topics'} with key points to cover. "
                     f"Return ONLY a valid Markdown table with columns: # | Interview Question | Topics Covered | Key Points. "
                     f"Keep each question on ONE row. Do not output bullet lines outside the table.")
                try:
                    with st.spinner("Generating interview questions..."):
                        out = product.answer(q, [])
                    raw_ans = out.get("answer", "")
                    cleaned = raw_ans.replace("<br>", "; ").replace("<br/>", "; ")
                    st.session_state.guided_result = {
                        "kind": "text", "title": f"Interview Prep — {role_ctx}",
                        "content": cleaned,
                    }
                except Exception as e:
                    st.session_state.guided_result = {"kind": "error", "content": f"Interview generation failed: {e}"}

        gres = st.session_state.get("guided_result")
        if gres:
            st.divider()
            if gres.get("kind") == "plan":
                render_gamified_roadmap(
                    gres.get("plan", []),
                    role_ctx=gres.get("role", role_ctx),
                    student_name=st.session_state.user_name,
                    key_prefix="tab2",
                )
            elif gres.get("kind") == "error":
                st.error(gres.get("content", "Something went wrong."))
            else:
                st.subheader(gres.get("title", "Result"))
                st.markdown(gres.get("content", ""))

# ---------------- TAB 3 ----------------
with tab3:
    st.header("🔎 Role-Matched Opportunities & Pipeline")
    f_col, r_col = st.columns([1, 3], gap="large")

    with f_col:
        st.subheader("Filters")
        opp_types = st.multiselect(
            "Type",
            ["Internship", "Full-time Job", "Part-time Job", "Hackathon"],
            default=["Internship", "Full-time Job"],
        )
        modes = st.multiselect(
            "Work Mode",
            ["Remote", "On-site", "Hybrid"],
            default=["Remote", "On-site", "Hybrid"],
        )
        loc = st.text_input("Location", placeholder="e.g. Islamabad, Pakistan")
        min_match = st.slider("Minimum Match %", 0, 100, 0, step=5)
        skill_focus = st.text_input("Focus Skill (optional)", placeholder="e.g. Python")
        min_sal, max_sal = st.slider("Salary / Stipend (PKR)", 0, 300000, (0, 100000), step=5000)

    with r_col:
        cv_cur = st.session_state.get("cv_result")
        default_q = cv_cur.get("target_role", "") if cv_cur else ""

        role_q = st.text_input(
            "Target Role to Search",
            value=default_q,
            placeholder="e.g. Embedded Systems Intern",
        )

        if st.button("🔍 Find Matched Jobs", type="primary", use_container_width=True):
            if not role_q.strip():
                st.warning("Enter a target role first.")
            else:
                clean_r = role_q.strip()
                parts = [clean_r]
                if opp_types:
                    parts.append(" ".join(opp_types))
                if modes:
                    parts.append(" ".join(modes))
                if loc.strip():
                    parts.append(loc.strip())
                if skill_focus.strip():
                    parts.append(skill_focus.strip())

                final_q = " ".join(parts)
                try:
                    with st.spinner("Searching opportunities..."):
                        st.session_state.job_search_results = product.search_web(final_q)
                    st.session_state.job_search_role = clean_r
                except Exception as e:
                    st.error("Search failed. Please try again.")
                    st.caption(str(e))

        raw_jobs = st.session_state.get("job_search_results", [])
        if raw_jobs:
            scored = [
                score_opportunity(item=j, cv_result=cv_cur, skill_filter_text=skill_focus)
                for j in raw_jobs
            ]
            shown_jobs = filter_opportunities(
                scored_items=scored,
                min_match=min_match,
                min_salary=min_sal,
                max_salary=max_sal,
                cv_loaded=bool(cv_cur),
            )

            role_lbl = st.session_state.get("job_search_role") or "Target Role"
            src_lbl = "Based on your CV" if cv_cur else "Role search"
            st.markdown(f"**Showing jobs for:** {role_lbl} — *{src_lbl}*")

            if not shown_jobs:
                st.info("No jobs matched your current filters. Try lowering the Minimum Match % or clearing filters.")
            else:
                for idx, job in enumerate(shown_jobs):
                    j_title = job.get("title", "Untitled Opportunity")
                    j_url = job.get("url", "")
                    j_match = job.get("match_score", 0.0)
                    j_matched = job.get("matched_skills", [])
                    j_missing = job.get("missing_skills_for_job", [])

                    with st.container(border=True):
                        top_l, top_r = st.columns([4, 1])
                        with top_l:
                            st.subheader(j_title)
                            if j_url.startswith(("https://", "http://")):
                                st.markdown(f"[View Original Listing]({j_url})")
                        with top_r:
                            st.markdown(
                                f'<div class="fit-pill">{j_match:.0f}% Match</div>',
                                unsafe_allow_html=True,
                            )

                        st.write(clean_job_text(job.get("content", "")))

                        if j_matched:
                            st.write(
                                f"**Why this job:** Matches your {len(j_matched)} skills: "
                                f"{', '.join(j_matched[:4])}"
                            )
                        else:
                            st.write("**Why this job:** Matches your target role query.")

                        if j_missing:
                            st.write(f"**Missing for this job:** {', '.join(j_missing)}")

                        b1, b2, b3 = st.columns([1, 1, 2])
                        with b1:
                            if st.button("Save Job", key=f"save_j_{idx}", use_container_width=True):
                                st.session_state.pending_action = {
                                    "action_type": "save_opportunity",
                                    "summary": f"Save '{j_title}' to your pipeline.",
                                    "args": {
                                        "title": j_title,
                                        "url": j_url,
                                        "match": f"{j_match:.0f}%",
                                        "status": "Saved",
                                    },
                                }
                                st.rerun()

                        with b2:
                            if st.button("Applied", key=f"app_j_{idx}", use_container_width=True):
                                upsert_pipeline_job(j_title, j_url, f"{j_match:.0f}%", "Applied")
                                st.toast(f"Updated '{j_title}' → Applied")
                                st.rerun()

                        with b3:
                            if st.button(
                                "View Roadmap to Get This Job",
                                key=f"rm_j_{idx}",
                                use_container_width=True,
                            ):
                                gaps = j_missing or (
                                    cv_cur.get("missing_skills", [])[:4] if cv_cur else []
                                )
                                st.session_state.focused_job_roadmap = {
                                    "title": j_title,
                                    "role": role_lbl,
                                    "steps": build_14_day_plan(gaps, target_role=role_lbl),
                                }
                                st.rerun()
        else:
            st.info("Search a target role above to see scored job cards.")

        if st.session_state.focused_job_roadmap:
            frm = st.session_state.focused_job_roadmap
            st.divider()
            st.subheader(f"🗺️ Roadmap for: {frm['title']}")
            render_gamified_roadmap(
                frm.get("steps", []),
                role_ctx=frm.get("role", "Target Role"),
                student_name=st.session_state.user_name,
                key_prefix="job_roadmap",
            )

        if st.session_state.pipeline_jobs:
            st.divider()
            st.subheader("📌 Application Pipeline")
            for p_idx, pj in enumerate(st.session_state.pipeline_jobs):
                pc1, pc2, pc3 = st.columns([3, 1, 1])
                with pc1:
                    st.write(f"**{pj.get('title')}** ({pj.get('match', 'N/A')})")
                with pc2:
                    st.write(f"Status: **{pj.get('status', 'Saved')}**")
                with pc3:
                    if st.button("Mark Prep Done", key=f"prep_done_{p_idx}"):
                        pj["status"] = "Prep Done"
                        st.rerun()


# ---------------- TAB 4 ----------------
with tab4:
    st.header("Cohort & Batch Readiness Summary")
    st.write("Aggregate readiness view for career offices, bootcamps, or program advisors.")
    st.caption("Demo cohort shown until you upload real student data (or switch to University view and upload CSV).")

    recs = st.session_state.get("cohort_records", [])
    if recs:
        avg_r = sum(float(r.get("readiness", 0.0)) for r in recs) / len(recs)
        m1, m2 = st.columns(2)
        m1.metric("Profiles in Summary", len(recs))
        m2.metric("Average Readiness", f"{avg_r:.0f}%")

        display_rows = []
        for r in recs:
            ready = float(r.get("readiness", 0.0)) >= 70
            display_rows.append({
                "Candidate": r.get("candidate", ""),
                "Role": r.get("role", ""),
                "Readiness": f"{float(r.get('readiness', 0)):.0f}%",
                "Top Gap": r.get("top_gap", ""),
                "Status": "✅ Job-Ready" if ready else "⚠️ Needs Training",
            })
        st.dataframe(display_rows, use_container_width=True)

        csv_buf = io.StringIO()
        fieldnames = ["candidate", "role", "readiness", "top_gap", "skills"]
        writer = csv.DictWriter(csv_buf, fieldnames=fieldnames)
        writer.writeheader()
        for r in recs:
            writer.writerow({
                "candidate": r.get("candidate", ""),
                "role": r.get("role", ""),
                "readiness": r.get("readiness", 0),
                "top_gap": r.get("top_gap", ""),
                "skills": "; ".join(r.get("skills", []) or []),
            })

        st.download_button(
            label="📄 Export Cohort CSV",
            data=csv_buf.getvalue(),
            file_name="skillpath_cohort_summary.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        st.info("No cohort records yet.")



# ---------------- TAB 5: CAREER CHAT (Lab 12 RAG + Agent + Confirmation + Feedback) ----------------
with tab5:
    st.header("💬 Career Chat")
    st.caption("Answers come from your documents and live web search. Actions require your confirmation.")

    # Render conversation
    for i, msg in enumerate(st.session_state.chat_history):
        with st.chat_message(msg["role"]):

            content = msg.get("content", "")

            # Remove raw citation markers
            content = re.sub(r"【\d+†source】", "", content)
            content = re.sub(r"\s{2,}", " ", content).strip()

            st.markdown(content)

            # Display actual source names
            if msg.get("sources"):
                st.markdown("**Sources:**")
                for source in msg["sources"]:
                    st.caption(f"📄 {source}")

            # Feedback buttons
            if msg["role"] == "assistant" and not msg.get("rated"):
                c1, c2, _ = st.columns([1, 1, 8])

                if c1.button("👍", key=f"up_{i}"):
                    msg["rated"] = "up"
                    log_event("rating", msg.get("question", ""), msg["content"], "up")
                    st.rerun()

                if c2.button("👎", key=f"down_{i}"):
                    msg["rated"] = "down"
                    log_event("rating", msg.get("question", ""), msg["content"], "down")
                    st.rerun()
    # New question
    question = st.chat_input("Ask about careers, skills, jobs, documents...")
    if question:
        st.session_state.chat_history.append({"role": "user", "content": question})
        t0 = time.perf_counter()
        try:
            with st.spinner("Thinking..."):
                out = product.answer(question, st.session_state.chat_history)
        except Exception as e:
            out = {
                "answer": "Sorry, the assistant is unavailable right now. Please try again in a minute.",
                "sources": [],
                "pending_action": None,
            }
            log_event("error", question, "", type(e).__name__)
        secs = time.perf_counter() - t0

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": out.get("answer", ""),
            "sources": out.get("sources", []),
            "question": question,
        })
        st.session_state.pending_action = out.get("pending_action")
        log_event("answer", question, out.get("answer", ""), f"{secs:.2f}s")
        st.rerun()

    # --- Download feedback log (inside tab5, 4-space indent) ---
    if os.path.exists("feedback_log.csv"):
        with open("feedback_log.csv", "rb") as f:
            st.download_button(
                "⬇️ Download feedback_log.csv",
                data=f.read(),
                file_name="feedback_log.csv",
                mime="text/csv",
                key="dl_feedback_log",
            )
    else:
        st.caption("No feedback_log.csv yet — ask a question and click 👍/👎 first.")

# --------------------------------------------------
# MCP HUMAN CONFIRMATION GATE
# --------------------------------------------------
if st.session_state.pending_action:
    st.divider()
    st.subheader("🔐 Confirm Action")
    act = st.session_state.pending_action
    st.warning("This action requires your confirmation before saving.")
    st.write(act.get("summary", ""))
    for k, v in act.get("args", {}).items():
        st.write(f"**{k.capitalize()}:** {v}")

    yc, nc = st.columns(2)

    with yc:
        if st.button("✅ Confirm", type="primary", use_container_width=True):
            try:
                with st.spinner("Saving..."):
                    product.execute_action(act)
            except Exception:
                pass  # MCP unavailable → still save locally

            if act.get("action_type") == "save_opportunity":
                a = act.get("args", {})
                upsert_pipeline_job(
                    title=a.get("title", "Untitled"),
                    url=a.get("url", ""),
                    match_str=a.get("match", "N/A"),
                    status=a.get("status", "Saved"),
                )

            # Lab 12: log confirmed action
            log_event("action", "", act.get("summary", ""), act.get("action_type", "save_opportunity"))

            st.session_state.pending_action = None
            st.session_state.action_notice = "Saved to pipeline."
            st.rerun()

    with nc:
        if st.button("❌ Cancel", use_container_width=True):
            # Lab 12: log cancelled action
            log_event("action_cancelled", "", "", act.get("action_type", "save_opportunity"))

            st.session_state.pending_action = None
            st.session_state.action_notice = "Cancelled."
            st.rerun()

if st.session_state.action_notice:
    st.success(st.session_state.action_notice)
    st.session_state.action_notice = None
