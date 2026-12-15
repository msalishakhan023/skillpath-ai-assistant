
import streamlit as st
import sys
import os
import re
import time
import csv
from datetime import datetime

# Add project directory
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import product

# Page configuration
st.set_page_config(
    page_title="SkillPath AI",
    page_icon="🎓",
    layout="centered"
)

# Application title
st.title("🎓 SkillPath AI")
st.subheader("Your AI-powered career and skill matcher")

st.write(
    "Ask career-related questions, explore skill gaps, "
    "and discover opportunities using AI."
)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_action" not in st.session_state:
    st.session_state.pending_action = None

if "feedback_given" not in st.session_state:
    st.session_state.feedback_given = set()

# Feedback log path
FEEDBACK_FILE = os.path.join(PROJECT_DIR, "feedback_log.csv")

# Privacy masking function
def mask_sensitive_data(text):
    text = re.sub(
        r'\b\d{5}-\d{7}-\d\b',
        '[CNIC MASKED]',
        text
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

# Save feedback
def save_feedback(message_index, rating):
    file_exists = os.path.exists(FEEDBACK_FILE)

    with open(FEEDBACK_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        if not file_exists:
            writer.writerow([
                "timestamp",
                "message_index",
                "rating"
            ])

        writer.writerow([
            datetime.now().isoformat(),
            message_index,
            rating
        ])

# Display previous conversation
for i, message in enumerate(st.session_state.messages):

    with st.chat_message(message["role"]):
        st.markdown(message["content"])

        if message.get("sources"):
            st.markdown("**Sources:**")

            for source in message["sources"]:
                st.write(f"- {source}")

        if message["role"] == "assistant":
            st.caption("Was this answer helpful?")

            col1, col2 = st.columns(2)

            with col1:
                if st.button("👍", key=f"up_{i}"):
                    save_feedback(i, "positive")
                    st.toast("Thank you for your feedback!")

            with col2:
                if st.button("👎", key=f"down_{i}"):
                    save_feedback(i, "negative")
                    st.toast("Thank you for your feedback!")

# Chat input
question = st.chat_input("Ask a career-related question...")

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

            sources = result.get("sources", [])

            if sources:
                st.markdown("**Sources:**")
                for source in sources:
                    st.write(f"- {source}")

            st.caption(f"Response time: {latency:.2f} seconds")

            st.session_state.messages.append({
                "role": "assistant",
                "content": result["answer"],
                "sources": sources
            })

            if result.get("pending_action"):
                st.session_state.pending_action = result["pending_action"]

                st.info(
                    "A career opportunity is ready to be saved. "
                    "Please review it below."
                )

    except Exception:
        st.error(
            "Sorry, something went wrong while processing your question. "
            "Please try again."
        )

# Pending action confirmation section
if st.session_state.pending_action:

    action = st.session_state.pending_action

    st.divider()
    st.subheader("Review proposed action")

    st.write(action.get("summary", "Save this opportunity?"))

    for key, value in action["args"].items():
        st.write(f"**{key.capitalize()}:** {value}")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Confirm", type="primary"):
            try:
                confirmation_result = product.execute_action(action)

                st.success("Opportunity saved successfully!")
                st.write(confirmation_result)

                st.session_state.pending_action = None

            except Exception:
                st.error("The opportunity could not be saved.")

    with col2:
        if st.button("Cancel"):
            st.session_state.pending_action = None
            st.info("Action cancelled. Nothing was saved.")
