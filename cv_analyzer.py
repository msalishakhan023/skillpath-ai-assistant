
import json
import re
from pypdf import PdfReader
from docx import Document

from week10_rag import chat, rag_answer
from product import _run_async, get_server_params, format_tool_result

from mcp import ClientSession
from mcp.client.stdio import stdio_client


def extract_cv_text(uploaded_file):
    filename = uploaded_file.name.lower()
    uploaded_file.seek(0)

    if filename.endswith(".pdf"):
        reader = PdfReader(uploaded_file)
        text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

    elif filename.endswith(".docx"):
        document = Document(uploaded_file)
        text = "\n".join(
            paragraph.text for paragraph in document.paragraphs
        )

    else:
        raise ValueError("Please upload a PDF or DOCX file.")

    text = text.strip()

    if not text:
        raise ValueError("No readable text found in this CV.")

    return text


def _extract_json(response):
    match = re.search(r"\{.*\}", response, re.DOTALL)

    if not match:
        raise ValueError("AI did not return valid JSON.")

    return json.loads(match.group())


def extract_cv_skills(cv_text):
    messages = [
        {
            "role": "system",
            "content": """
Extract only skills explicitly supported by the CV.
Do not invent skills or assume knowledge from project titles.
Return valid JSON in this format:
{"skills": ["Python", "C++"]}
"""
        },
        {
            "role": "user",
            "content": f"Extract skills from this CV:\n\n{cv_text}"
        }
    ]

    response = chat(
        messages,
        temperature=0.0,
        max_tokens=512
    )

    skills = _extract_json(response).get("skills", [])

    if not isinstance(skills, list) or not skills:
        raise ValueError("No skills could be extracted from this CV.")

    return skills


def generate_required_skills(target_role):
    question = (
        f"What skills, qualifications, tools, and competencies "
        f"are required for a {target_role}?"
    )

    career_context = rag_answer(question)

    if isinstance(career_context, dict):
        found = career_context.get("found", False)
        career_context = career_context.get("answer", "")
    else:
        found = bool(career_context)

    if not found:
        career_context = (
            "No sufficiently relevant information was found "
            "in the uploaded career documents. Use your general "
            "professional knowledge to identify typical "
            "requirements for this career."
        )

    messages = [
        {
            "role": "system",
            "content": """
You are a professional career guidance assistant.

Identify the skills and competencies normally required
for the specified career.

Use the supplied career documents when relevant.
If they do not contain enough information, use your
general professional knowledge.

Include relevant technical skills, practical skills,
soft skills, tools and professional competencies.

For teaching roles, consider lesson planning,
classroom management, communication, assessment,
subject knowledge and teaching methods where relevant.

Do not assume every career requires programming.
Avoid duplicates and irrelevant requirements.

Return ONLY valid JSON:
{"required_skills": ["Skill 1", "Skill 2"]}
"""
        },
        {
            "role": "user",
            "content": (
                f"Target role: {target_role}\n"
                f"Career information:\n{career_context}"
            )
        }
    ]

    response = chat(
        messages,
        temperature=0.0,
        max_tokens=700
    )

    skills = _extract_json(response).get("required_skills", [])

    if not isinstance(skills, list) or not skills:
        raise ValueError("Could not identify career requirements.")

    return skills


async def _compare_skills(current_skills, required_skills):
    async with stdio_client(get_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            listed = await session.list_tools()

            if "analyze_skill_gaps" not in {
                tool.name for tool in listed.tools
            }:
                raise RuntimeError("MCP skill-gap tool is unavailable.")

            result = await session.call_tool(
                "analyze_skill_gaps",
                {
                    "current_skills": current_skills,
                    "required_skills": required_skills
                }
            )

            if getattr(result, "isError", False):
                raise RuntimeError(format_tool_result(result))

            return json.loads(format_tool_result(result))


def analyze_cv_for_role(uploaded_file, target_role):
    if not target_role or not target_role.strip():
        raise ValueError("Please enter a target career role.")

    cv_text = extract_cv_text(uploaded_file)

    current_skills = extract_cv_skills(cv_text)

    required_skills = generate_required_skills(target_role)

    gap_analysis = _run_async(
        _compare_skills(current_skills, required_skills)
    )

    return {
        "target_role": target_role,
        "extracted_skills": current_skills,
        "required_skills": required_skills,
        "matched_skills": gap_analysis["matched_skills"],
        "missing_skills": gap_analysis["missing_skills"],
        "total_required": gap_analysis["total_required"],
        "skills_matched": gap_analysis["skills_matched"],
        "match_percentage": gap_analysis["match_percentage"]
    }
