
import json
import re
import time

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
    if not response or not response.strip():
        raise ValueError("AI returned an empty response.")

    text = response.strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE
    )
    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    start = 0

    while True:
        idx = text.find("{", start)

        if idx == -1:
            break

        try:
            obj, _ = decoder.raw_decode(text[idx:])

            if isinstance(obj, dict):
                return obj

        except json.JSONDecodeError:
            pass

        start = idx + 1

    first = text.find("{")
    last = text.rfind("}")

    if first != -1 and last != -1 and last > first:
        try:
            return json.loads(text[first:last + 1])
        except json.JSONDecodeError:
            pass

    raise ValueError(
        f"AI did not return valid JSON. Preview: {response[:200]}"
    )


def analyze_cv_and_requirements(cv_text, target_role):

    question = (
        f"What skills, qualifications, tools, and competencies "
        f"are required for a {target_role}?"
    )

    # STEP 1: RAG retrieval
    rag_start = time.perf_counter()

    career_context = rag_answer(question)

    print(
        f"[PERFORMANCE] RAG retrieval: "
        f"{time.perf_counter() - rag_start:.2f}s"
    )

    if isinstance(career_context, dict):
        found = career_context.get("found", False)
        career_context = career_context.get("answer", "")
    else:
        found = bool(career_context)

    if not found:
        career_context = (
            "No sufficiently relevant information was found "
            "in the career documents. Use general professional "
            "knowledge to identify typical role requirements."
        )

    # STEP 2: Combined AI analysis
    messages = [
        {
            "role": "system",
            "content": """
You are a professional career guidance assistant.

Analyze the supplied CV and target career role.

1. Extract only skills explicitly supported by the CV.
2. Identify skills normally required for the target role.
3. Use the supplied career context when relevant.
4. Do not invent CV skills.
5. Avoid duplicate or irrelevant skills.
6. Include technical, practical and soft skills.

Return ONLY valid JSON in this exact format:
{
  "current_skills": ["Python", "Communication"],
  "required_skills": ["Python", "Problem Solving"]
}
"""
        },
        {
            "role": "user",
            "content": (
                f"TARGET ROLE:\n{target_role}\n\n"
                f"CAREER CONTEXT:\n{career_context}\n\n"
                f"CV CONTENT:\n{cv_text}"
            )
        }
    ]

    ai_start = time.perf_counter()

    response = chat(
        messages,
        temperature=0.0,
        max_tokens=1200
    )

    print(
        f"[PERFORMANCE] Combined AI call: "
        f"{time.perf_counter() - ai_start:.2f}s"
    )

    data = _extract_json(response)

    current_skills = data.get("current_skills", [])
    required_skills = data.get("required_skills", [])

    if not isinstance(current_skills, list) or not current_skills:
        raise ValueError("No skills could be extracted from this CV.")

    if not isinstance(required_skills, list) or not required_skills:
        raise ValueError("Could not identify career requirements.")

    return current_skills, required_skills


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

    # STEP 1: Extract CV text
    cv_text = extract_cv_text(uploaded_file)

    # STEP 2: Extract and identify skills
    current_skills, required_skills = analyze_cv_and_requirements(
        cv_text,
        target_role.strip()
    )

    # STEP 3: MCP skill-gap comparison
    mcp_start = time.perf_counter()

    gap_analysis = _run_async(
        _compare_skills(current_skills, required_skills)
    )

    print(
        f"[PERFORMANCE] MCP comparison: "
        f"{time.perf_counter() - mcp_start:.2f}s"
    )

    # STEP 4: Return results
    return {
        "target_role": target_role.strip(),
        "extracted_skills": current_skills,
        "required_skills": required_skills,
        "matched_skills": gap_analysis["matched_skills"],
        "missing_skills": gap_analysis["missing_skills"],
        "total_required": gap_analysis["total_required"],
        "skills_matched": gap_analysis["skills_matched"],
        "match_percentage": gap_analysis["match_percentage"]
    }
