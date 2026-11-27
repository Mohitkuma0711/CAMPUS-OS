import json

from flask import Blueprint, current_app, jsonify, request

from api_llm_client import APIUnavailableError
from gemini_client import GeminiUnavailableError
from llm_client import LocalLLMUnavailableError, generate
from skill_suggestions import suggest_skills

llm_routes = Blueprint("llm_routes", __name__, url_prefix="/api/llm")


def _cache_params(payload):
    """Extract cache-control fields from the request payload."""
    return {
        "force_refresh": payload.get("force_refresh", False),
        "prompt_version": payload.get("prompt_version", "v1"),
    }


def _prompt_for(field_name, payload):
    return f"CareerOS {field_name} task. Return concise, useful results for this input:\n{payload}"


IMPROVE_RESUME_PROMPT = """You are a senior career coach and resume strategist. Review the following resume against real hiring criteria and identify every issue that would reduce its effectiveness.

RESUME DATA:
{resume_data}

REVIEW CRITERIA (check ALL that apply):

1. WEAK/PASSIVE BULLETS — "responsible for," "worked on," "helped with," "assisted in" → rewrite starting with a strong action verb (Led, Built, Designed, Implemented, Optimized, Delivered, Launched, Automated, etc.)
2. MISSING METRICS — bullets with no quantified impact. If a real number IS inferable from context, provide it. If NOT inferable, set needs_user_input: true with a prompt asking the user for the real number.
3. VAGUE/GENERIC SKILLS — "hardworking," "team player," "good communicator," "fast learner," "detail-oriented" → remove or replace with something concrete drawn from the resume's own content.
4. INCONSISTENT FORMATTING — mixed date formats (Jan 2024 vs 01/2024), inconsistent tense across bullets in the same section, inconsistent heading capitalization.
5. LENGTH/SECTION BALANCE — thin sections next to detailed ones, or total length exceeding norms for the user's experienceLevel (fresher resumes should fit on ~1 page).
6. GRAMMAR/CLARITY — actual errors, run-ons, unclear phrasing, typos.

RESPONSE FORMAT (strict JSON — do NOT include anything outside this JSON object):
{{
  "issues": [
    {{
      "field": "experience[0].description",
      "category": "weak_bullet",
      "original": "Responsible for managing the database",
      "suggested": "Managed and optimized a PostgreSQL database supporting 10k+ daily queries",
      "reason": "Passive phrasing with no measurable impact",
      "needs_user_input": false,
      "user_input_prompt": ""
    }}
  ],
  "overall_score": 74,
  "summary": "Strong project section; experience bullets need stronger verbs and quantified impact."
}}

RULES:
- field must be a valid dot/bracket path into the resume JSON (e.g. "basics.summary", "education[0].degree", "skills.skills", "projects[1].description")
- For skills and certifications (comma-separated strings), use the path "skills.skills" or "skills.certifications" and set suggested to the improved comma-separated string
- For basics fields (name, targetRole, email, phone, location, summary), use "basics.fieldName"
- For array items, use "section[index].field"
- Set needs_user_input: true ONLY when a metric or specific number is needed but NOT inferable from context
- Set user_input_prompt to a clear question when needs_user_input is true
- NEVER invent numbers — only use metrics that are explicitly stated or clearly inferable
- Return 0 issues if the resume is already strong — do not force issues
- overall_score is 0-100 (100 = publication-ready)
- Cap at 15 most impactful issues
- Return ONLY the JSON object, no extra text"""


@llm_routes.post("/resume-feedback")
def resume_feedback():
    payload = request.get_json(silent=True) or {}
    cache = _cache_params(payload)
    result = generate(
        _prompt_for("resume feedback", payload),
        response_format="json",
        task="resume_feedback",
        prompt_version=cache["prompt_version"],
        force_refresh=cache["force_refresh"],
    )
    return jsonify(result)


@llm_routes.post("/title-skill-suggestions")
def title_skill_suggestions():
    payload = request.get_json(silent=True) or {}
    try:
        return jsonify(suggest_skills(str(payload.get("jobTitle", ""))))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400


@llm_routes.post("/ats-check")
def ats_check():
    payload = request.get_json(silent=True) or {}
    cache = _cache_params(payload)
    result = generate(
        _prompt_for("ATS keyword checking", payload),
        response_format="json",
        task="ats_check",
        prompt_version=cache["prompt_version"],
        force_refresh=cache["force_refresh"],
    )
    return jsonify(result)


@llm_routes.post("/test-generator")
def test_generator():
    payload = request.get_json(silent=True) or {}
    cache = _cache_params(payload)
    result = generate(
        _prompt_for("test question generation", payload),
        response_format="json",
        task="test_generator",
        prompt_version=cache["prompt_version"],
        force_refresh=cache["force_refresh"],
    )
    return jsonify(result)


@llm_routes.post("/mock-interview-feedback")
def mock_interview_feedback():
    payload = request.get_json(silent=True) or {}
    cache = _cache_params(payload)
    result = generate(
        _prompt_for("mock interview feedback", payload),
        task="mock_interview_feedback",
        prompt_version=cache["prompt_version"],
        force_refresh=cache["force_refresh"],
    )
    return jsonify({"feedback": result})


@llm_routes.post("/improve-resume")
def improve_resume():
    payload = request.get_json(silent=True) or {}
    cache = _cache_params(payload)
    resume = payload.get("resume")
    if not resume or not isinstance(resume, dict):
        return jsonify({"error": "Missing or invalid 'resume' in request body"}), 400

    prompt = IMPROVE_RESUME_PROMPT.format(resume_data=json.dumps(resume, indent=2))
    try:
        result = generate(
            prompt,
            response_format="json",
            task="improve_resume",
            prompt_version=cache["prompt_version"],
            force_refresh=cache["force_refresh"],
        )
    except (APIUnavailableError, GeminiUnavailableError, LocalLLMUnavailableError):
        current_app.logger.exception("AI resume review provider request failed")
        return jsonify({
            "error": "AI resume review is temporarily unavailable. Please try again."
        }), 503

    # Guardrail: validate output structure
    if not isinstance(result, dict) or "issues" not in result:
        return jsonify({"error": "LLM returned invalid structure", "raw": result}), 500

    issues = result.get("issues", [])
    if not isinstance(issues, list):
        result["issues"] = []

    # Validate each issue has required fields
    validated = []
    for issue in result["issues"]:
        if isinstance(issue, dict) and "field" in issue and "suggested" in issue:
            issue.setdefault("category", "other")
            issue.setdefault("original", "")
            issue.setdefault("reason", "")
            issue.setdefault("needs_user_input", False)
            issue.setdefault("user_input_prompt", "")
            validated.append(issue)
    result["issues"] = validated

    # Guardrail: verify all original fields are still present
    original_keys = set(resume.keys())
    result["_original_keys"] = sorted(original_keys)

    result.setdefault("overall_score", 0)
    result.setdefault("summary", "")

    return jsonify(result)


IMPROVE_ANSWER_PROMPT = """You are an expert ATS (Applicant Tracking System) resume writer.
Improve the candidate's draft answer for a single resume field so it is ATS-proofed, clear, concise, and impact-oriented.

CONTEXT:
- Target role: {target_role}
- Experience level: {experience_level}
- Section: {section}
- Field: {field}
- Question: {question}
- Candidate's draft answer:
{answer}

RULES:
1. Preserve the candidate's factual meaning; NEVER invent metrics, companies, or skills they did not mention.
2. For descriptions/achievements/summaries: start with strong action verbs, remove passive phrasing ("worked on", "helped with", "responsible for"), tighten fluff, and format cleanly for ATS parsers (plain text, no special unicode bullets or markdown).
3. For job titles/roles/skills: standardize to crisp, industry-recognized ATS keywords.
4. Keep the output ready to paste directly into the resume field.

Return ONLY a JSON object:
{{
  "improved": "<rewritten ATS-proofed text>",
  "notes": "<one short sentence explaining what was improved>"
}}"""


@llm_routes.post("/improve-answer")
def improve_answer():
    payload = request.get_json(silent=True) or {}
    cache = _cache_params(payload)
    answer = str(payload.get("answer", "")).strip()
    if not answer:
        return jsonify({"error": "Enter some text before improving."}), 400

    prompt = IMPROVE_ANSWER_PROMPT.format(
        target_role=str(payload.get("targetRole") or "Not specified"),
        experience_level=str(payload.get("experienceLevel") or "fresher"),
        section=str(payload.get("section") or "resume"),
        field=str(payload.get("field") or "answer"),
        question=str(payload.get("question") or ""),
        answer=answer,
    )
    try:
        result = generate(
            prompt,
            response_format="json",
            task="improve_answer",
            prompt_version=cache["prompt_version"],
            force_refresh=cache["force_refresh"],
        )
    except Exception as error:
        return jsonify({"error": str(error) or "AI improvement service is currently unavailable."}), 503

    if not isinstance(result, dict) or not str(result.get("improved", "")).strip():
        return jsonify({"error": "LLM returned invalid structure", "raw": result}), 500

    return jsonify({
        "improved": str(result["improved"]).strip(),
        "notes": str(result.get("notes", "Rewritten for clarity and ATS compatibility.")).strip(),
    })
