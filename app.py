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
from career_engine import (
    score_opportunity,
    filter_opportunities,
    build_skill_roadmap,
    is_skill_matched,
)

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
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1150px;
    }

    .hero {
        padding: 28px;
        border-radius: 18px;
        background: linear-gradient(120deg, #172554, #1e40af);
        color: white;
        margin-bottom: 25px;
    }

    .hero h1 {
        color: white;
        margin-bottom: 5px;
    }

    .hero p {
        color: #dbeafe;
        font-size: 16px;
    }

    .result-card {
        padding: 18px;
        border: 1px solid rgba(128,128,128,0.3);
        border-radius: 12px;
        margin-bottom: 12px;
    }

    .skill-match {
        padding: 7px 11px;
        margin: 4px;
        display: inline-block;
        border-radius: 8px;
        background: rgba(34,197,94,0.13);
    }

    .skill-missing {
        padding: 7px 11px;
        margin: 4px;
        display: inline-block;
        border-radius: 8px;
        background: rgba(239,68,68,0.12);
    }

    [data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,0.25);
        padding: 15px;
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
    "action_notice": None,
    "job_search_results": [],
    "job_search_query": "",
    "saved_opportunities": [],
    "completed_roadmap_steps": set(),
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# --------------------------------------------------
# 4. PRIVACY AND FEEDBACK
# --------------------------------------------------

def mask_sensitive_data(text):

    text = re.sub(
        r'\b\d{5}-\d{7}-\d\b',
        '[CNIC MASKED]',
        str(text)
    )

    text = re.sub(
        r'\b\d{11}\b',
        '[PHONE MASKED]',
        text
    )

    text = re.sub(
        r'[\w\.-]+@[\w\.-]+\.\w+',
        '[EMAIL MASKED]',
        text
    )

    return text


def save_feedback(message_index, rating):

    file_exists = os.path.exists(FEEDBACK_FILE)

    messages = st.session_state.messages

    user_query = ""

    for previous in reversed(messages[:message_index]):
        if previous["role"] == "user":
            user_query = mask_sensitive_data(
                previous["content"]
            )
            break

    with open(
        FEEDBACK_FILE,
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        if not file_exists:
            writer.writerow([
                "timestamp",
                "message_index",
                "rating",
                "user_query"
            ])

        writer.writerow([
            datetime.now().isoformat(),
            message_index,
            rating,
            user_query
        ])


# --------------------------------------------------
# 5. HEADER & SIDEBAR TRACKER
# --------------------------------------------------

st.markdown("""
<div class="hero">
    <h1>🎓 SkillPath AI</h1>
    <p>Your AI-powered career and skill matching assistant.</p>
    <p>Role-specific skill gap diagnostics, actionable portfolio roadmaps,
    and guided opportunity tracking.</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.title("🎓 SkillPath AI")
    st.caption("Structured Career & Skill Workspace")

    st.divider()

    st.markdown("### Readiness Snapshot")
    cv_active = st.session_state.get("cv_result")
    saved_count = len(st.session_state.get("saved_opportunities", []))
    done_steps = len(st.session_state.get("completed_roadmap_steps", set()))

    if cv_active:
        st.write(f"**Target Role:** {cv_active.get('target_role', 'N/A')}")
        st.write(f"**Saved Opportunities:** {saved_count}")
        st.write(f"**Roadmap Milestones Done:** {done_steps}")
    else:
        st.caption("Upload & analyze a CV to track role readiness.")
        st.write(f"**Saved Opportunities:** {saved_count}")

    st.divider()

    st.caption(
        "Powered by RAG, Large Language Models, "
        "and Model Context Protocol (MCP)."
    )


# --------------------------------------------------
# 6. MAIN APPLICATION TABS
# --------------------------------------------------

tabs = st.tabs([
    "📄 CV & Roadmap",
    "💬 Career Assistant",
    "🔎 Job & Internship Hunt"
])

cv_tab = tabs[0]
chat_tab = tabs[1]
job_tab = tabs[2]


# --------------------------------------------------
# 7. CV ANALYZER & ACTIONABLE ROADMAP
# --------------------------------------------------

with cv_tab:

    st.header("Analyze Your CV & Build Action Roadmap")
    st.write(
        "Upload your CV and specify your target role. "
        "SkillPath AI maps your profile against role requirements, "
        "highlights gaps, and turns them into weekly portfolio deliverables."
    )

    st.info(
        "Supported formats: PDF and DOCX. "
        "Your uploaded CV is processed in memory and "
        "is not permanently saved by this application."
    )

    uploaded_cv = st.file_uploader(
        "Upload your CV",
        type=["pdf", "docx"],
        key="cv_upload"
    )

    target_role = st.text_input(
        "What career role are you targeting?",
        placeholder="e.g. Machine Learning Engineer"
    )

    consent = st.checkbox(
        "I understand that my CV text will be sent to "
        "the configured AI provider for skill analysis."
    )

    if st.button(
        "✨ Analyze My CV",
        type="primary",
        use_container_width=True
    ):

        if uploaded_cv is None:
            st.warning("Please upload your CV first.")

        elif not target_role.strip():
            st.warning("Please enter your target career role.")

        elif not consent:
            st.warning(
                "Please provide consent before submitting "
                "your CV for AI analysis."
            )

        else:

            try:
                with st.spinner(
                    "Analyzing your CV and comparing career skills..."
                ):

                    raw_res = analyze_cv_for_role(
                        uploaded_file=uploaded_cv,
                        target_role=target_role.strip()
                    )

                    # Re-check matching using improved skill matcher if analyzer returned low/empty matches
                    extracted_skills = raw_res.get("extracted_skills", [])
                    required_skills = raw_res.get("required_skills", [])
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
                    st.session_state.completed_roadmap_steps = set()

                st.success("Your CV analysis is complete!")

            except Exception:
                st.session_state.cv_result = None

                st.error(
                    "We couldn't analyze this CV. "
                    "Please check the file and try again."
                )

    result = st.session_state.cv_result

    if result:

        st.divider()

        st.subheader(
            f"Career Analysis: {result['target_role']}"
        )

        st.write(
            "Here is how your current skills compare "
            "with the selected career."
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Skill Match",
            f"{result['match_percentage']:.1f}%"
        )

        col2.metric(
            "Matched Skills",
            result["skills_matched"]
        )

        col3.metric(
            "Missing Skills",
            len(result["missing_skills"])
        )

        st.progress(
            max(
                0.0,
                min(
                    1.0,
                    float(result["match_percentage"]) / 100
                )
            )
        )

        st.divider()

        left, right = st.columns(2)

        with left:
            st.subheader("✅ Matched Skills")

            if result["matched_skills"]:
                for skill in result["matched_skills"]:
                    st.markdown(
                        f'<div class="skill-match">✓ {skill}</div>',
                        unsafe_allow_html=True
                    )
            else:
                st.write("No matching skills identified yet.")

        with right:
            st.subheader("📌 Skills to Develop")

            if result["missing_skills"]:
                for skill in result["missing_skills"]:
                    st.markdown(
                        f'<div class="skill-missing">+ {skill}</div>',
                        unsafe_allow_html=True
                    )
            else:
                st.write("All identified requirements matched!")

        if result.get("missing_skills"):
            st.divider()
            st.subheader("🗺️ Actionable Skill Roadmap")
            st.caption(
                "Check off milestones as you build proof for each skill gap."
            )
            roadmap = build_skill_roadmap(
                result["missing_skills"],
                result.get("target_role", "")
            )

            done_count = 0
            for step_item in roadmap:
                step_key = f"{result.get('target_role', '')}_{step_item['step']}_{step_item['skill']}"
                is_done = step_key in st.session_state.completed_roadmap_steps

                with st.container(border=True):
                    checked = st.checkbox(
                        f"**{step_item['week']} — {step_item['skill']}**",
                        value=is_done,
                        key=f"chk_{step_key}"
                    )
                    if checked:
                        st.session_state.completed_roadmap_steps.add(step_key)
                        done_count += 1
                    else:
                        st.session_state.completed_roadmap_steps.discard(step_key)

                    st.write(f"**Action:** {step_item['action']}")
                    st.caption(
                        f"Portfolio Deliverable: {step_item['proof']}"
                    )

            st.progress(done_count / len(roadmap))
            st.caption(
                f"Roadmap Progress: {done_count} of {len(roadmap)} milestones completed."
            )

        st.divider()

        with st.expander("View all extracted CV skills"):
            st.write(result["extracted_skills"])

        with st.expander("View career requirements"):
            st.write(result["required_skills"])

        st.caption(
            "Career requirements are generated from the "
            "available career knowledge base. This is an "
            "AI-assisted estimate, not a formal hiring assessment."
        )


# --------------------------------------------------
# 8. CAREER ASSISTANT
# --------------------------------------------------

with chat_tab:

    st.header("Your Career Assistant")

    st.write(
        "Ask targeted questions about role preparation, "
        "project scoping, technical interviews, and skill gaps."
    )

    cv_ctx = st.session_state.get("cv_result")
    if cv_ctx:
        st.caption(
            f"Active CV Context: Target Role = **{cv_ctx.get('target_role', '')}** | "
            f"Missing Skills = {', '.join(cv_ctx.get('missing_skills', [])[:5]) or 'None'}"
        )

    for i, message in enumerate(st.session_state.messages):

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

            if message.get("sources"):
                with st.expander("📚 View Sources"):
                    for source in message["sources"]:
                        st.write(f"- {source}")

            if message["role"] == "assistant":

                if i not in st.session_state.feedback_given:

                    st.caption("Was this answer helpful?")

                    col1, col2 = st.columns(2)

                    with col1:
                        if st.button(
                            "👍 Helpful",
                            key=f"up_{i}"
                        ):
                            save_feedback(i, "positive")
                            st.session_state.feedback_given.add(i)
                            st.toast("Thank you for your feedback!")
                            st.rerun()

                    with col2:
                        if st.button(
                            "👎 Not helpful",
                            key=f"down_{i}"
                        ):
                            save_feedback(i, "negative")
                            st.session_state.feedback_given.add(i)
                            st.toast("Thank you for your feedback!")
                            st.rerun()

                else:
                    st.caption("Feedback recorded. Thank you!")

    question = st.chat_input(
        "Ask SkillPath AI about your career..."
    )

    if question:

        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):
            st.markdown(question)

        start_time = time.time()

        try:
            with st.chat_message("assistant"):
                with st.spinner("SkillPath AI is thinking..."):

                    result = product.answer(
                        question,
                        st.session_state.messages[:-1]
                    )

                latency = time.time() - start_time

                st.markdown(result["answer"])

                if result.get("sources"):
                    with st.expander("📚 View Sources"):
                        for source in result["sources"]:
                            st.write(f"- {source}")

            st.session_state.messages.append({
                "role": "assistant",
                "content": result["answer"],
                "sources": result.get("sources", []),
                "latency": latency
            })

            if result.get("pending_action"):
                st.session_state.pending_action = (
                    result["pending_action"]
                )

            st.rerun()

        except Exception as e:
            st.error(
                "Sorry, something went wrong while "
                "processing your question."
            )
            st.code(traceback.format_exc())


# --------------------------------------------------
# 9. JOB & INTERNSHIP HUNT
# --------------------------------------------------

with job_tab:

    st.header("🔎 Find Your Next Opportunity")
    st.write(
        "Discover roles scored against your CV skills, "
        "filtered by your thresholds, and queued for confirmation."
    )

    filter_col, results_col = st.columns(
        [1, 3],
        gap="large"
    )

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

        st.markdown("**Minimum Match Score**")

        min_match = st.slider(
            "Match percentage",
            min_value=0,
            max_value=100,
            value=50,
            step=5
        )

        st.markdown("**Skills**")

        skill_filter = st.text_input(
            "Filter by skill",
            placeholder="e.g. Python, Machine Learning"
        )

        st.markdown("**Stipend / Salary Range (PKR)**")

        min_salary, max_salary = st.slider(
            "Compensation range",
            min_value=0,
            max_value=300000,
            value=(0, 100000),
            step=5000
        )

    with results_col:

        search_query = st.text_input(
            "Search opportunities",
            placeholder="e.g. AI internships in Pakistan..."
        )

        search_button = st.button(
            "🔍 Search Opportunities",
            type="primary",
            use_container_width=True
        )

        if search_button:

            if not search_query.strip():
                st.warning(
                    "Please enter a job title, career, or skill to search."
                )

            else:
                query_parts = [search_query.strip()]

                cv_result = st.session_state.get("cv_result")

                if cv_result:
                    target_role_val = cv_result.get("target_role", "")
                    extracted_skills = cv_result.get("extracted_skills", [])

                    if target_role_val:
                        query_parts.append(target_role_val)

                    if extracted_skills:
                        query_parts.append(" ".join(extracted_skills[:8]))

                if location.strip():
                    query_parts.append(location.strip())

                if opportunity_types:
                    query_parts.append(" ".join(opportunity_types))

                if work_modes:
                    query_parts.append(" ".join(work_modes))

                if skill_filter.strip():
                    query_parts.append(skill_filter.strip())

                final_query = " ".join(query_parts)

                try:
                    with st.spinner("Finding opportunities..."):
                        st.session_state.job_search_results = (
                            product.search_web(final_query)
                        )

                    st.session_state.job_search_query = final_query

                except Exception as e:
                    st.error(
                        "Unable to search for opportunities. Please try again."
                    )
                    st.caption(str(e))

        results = st.session_state.job_search_results

        if results:
            cv_data = st.session_state.get("cv_result")
            scored = [
                score_opportunity(
                    item=r,
                    cv_result=cv_data,
                    skill_filter_text=skill_filter
                )
                for r in results
            ]

            filtered_results = filter_opportunities(
                scored_items=scored,
                min_match=min_match,
                min_salary=min_salary,
                max_salary=max_salary,
                cv_loaded=bool(cv_data)
            )

            st.subheader("🎯 Matched Opportunities")

            st.caption(
                f"Search: {st.session_state.get('job_search_query', '')}"
            )

            st.write(
                f"Showing {len(filtered_results)} of {len(results)} results "
                f"(Min Match: {min_match}%)."
            )

            if not filtered_results:
                st.warning(
                    "No opportunities matched your current slider thresholds. "
                    "Try lowering Minimum Match Score or adjusting salary range."
                )

            for i, item in enumerate(filtered_results):
                with st.container(border=True):
                    top_c1, top_c2 = st.columns([4, 1])

                    with top_c1:
                        st.subheader(
                            item.get("title", "Untitled Opportunity")
                        )
                        st.caption(item.get("url", ""))

                    with top_c2:
                        st.metric(
                            "Fit Score",
                            f"{item.get('match_score', 0):.0f}%"
                        )

                    st.write(
                        item.get("content", "No description available.")
                    )

                    if item.get("matched_skills"):
                        st.markdown(
                            "**Matched Skills:** "
                            + ", ".join(item["matched_skills"])
                        )

                    if item.get("estimated_salary_pkr"):
                        st.caption(
                            f"Detected Compensation: ~PKR {item['estimated_salary_pkr']:,}"
                        )

                    btn_col1, btn_col2 = st.columns([1, 2])

                    with btn_col1:
                        if st.button(
                            "📌 Queue for Save",
                            key=f"queue_job_{i}"
                        ):
                            st.session_state.pending_action = {
                                "action_type": "save_opportunity",
                                "summary": (
                                    f"Save opportunity "
                                    f"'{item.get('title', 'Untitled')}' "
                                    f"for follow-up."
                                ),
                                "args": {
                                    "title": item.get("title", "Untitled"),
                                    "url": item.get("url", ""),
                                    "fit_score": f"{item.get('match_score', 0):.0f}%"
                                }
                            }
                            st.rerun()

                    with btn_col2:
                        url = item.get("url", "")
                        if url.startswith(("https://", "http://")):
                            st.markdown(
                                f"[View Original Opportunity]({url})"
                            )

                    st.caption(
                        "Verify the original listing for application "
                        "status, eligibility, deadlines, and compensation."
                    )

        else:
            st.info(
                "Search for jobs and internships to see opportunities here."
            )

            if not st.session_state.get("cv_result"):
                st.caption(
                    "Tip: Analyze your CV first to enable personalized "
                    "career recommendations in a later step."
                )

        if st.session_state.saved_opportunities:
            st.divider()
            st.subheader("📁 Saved Opportunities Queue")
            for idx, saved in enumerate(st.session_state.saved_opportunities, start=1):
                st.write(
                    f"{idx}. **{saved.get('title', 'Untitled')}** "
                    f"(Fit: {saved.get('fit_score', 'N/A')}) — {saved.get('url', '')}"
                )


# --------------------------------------------------
# 10. MCP HUMAN CONFIRMATION GATE
# --------------------------------------------------

if st.session_state.pending_action:

    st.divider()

    st.subheader("🔐 Review Proposed Action")

    action = st.session_state.pending_action

    st.warning(
        "This action will only be executed after your confirmation."
    )

    st.write(
        action.get("summary", "Review this opportunity.")
    )

    for key, value in action.get("args", {}).items():
        st.write(f"**{key.capitalize()}:** {value}")

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "✅ Confirm and Save",
            type="primary",
            use_container_width=True
        ):

            try:

                with st.spinner("Saving opportunity..."):

                    confirmation_result = product.execute_action(
                        action
                    )

                if action.get("action_type") == "save_opportunity":
                    st.session_state.saved_opportunities.append(
                        action.get("args", {})
                    )

                st.session_state.pending_action = None

                st.session_state.action_notice = (
                    "Opportunity saved successfully!"
                )

                st.rerun()

            except Exception:

                st.error(
                    "The opportunity could not be saved. "
                    "Please try again."
                )

    with col2:

        if st.button(
            "❌ Cancel",
            use_container_width=True
        ):

            st.session_state.pending_action = None

            st.session_state.action_notice = (
                "Action cancelled. Nothing was saved."
            )

            st.rerun()


if st.session_state.action_notice:

    st.success(st.session_state.action_notice)
    st.session_state.action_notice = None
