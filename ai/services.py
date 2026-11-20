from operations.services import create_approval_request
import os
from google import genai
import json
from operations.models import TeamMember

from operations.services import (
    get_task_counts,
    get_tasks_by_member_name,
    get_today_reports,
)

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

client = genai.Client(api_key=GEMINI_API_KEY)

VAGUE_ANSWERS = [
    "worked",
    "continue",
    "problems",
    "nothing",
]

VAGUE_WORK_ANSWERS = [
    "worked",
    "nothing",
    "done",
]

VAGUE_NEXT_STEP_ANSWERS = [
    "continue",
    "work",
    "nothing",
    "tomorrow",
]

VAGUE_BLOCKER_ANSWERS = [
    "problems",
    "issues",
]

#---------- Urgent part ----------
URGENT_PHRASES = [
    "production is down",
    "production outage",
    "system is down",
    "critical",
    "users cannot access",
    "database connection failure",
]

def analyze_report(work_done, next_steps, blockers):
    # 1. Basic Python validation
    fields = {
        "work_done": work_done,
        "next_steps": next_steps,
        "blockers": blockers,
    }

    for field, value in fields.items():
        if not value.strip():
            return {
                "is_clear": False,
                "needs_follow_up": True,
                "field": field,
                "reason": f"{field} is empty.",
                "follow_up_question": f"Please provide your {field.replace('_', ' ')}.",
            }

    # 2. Prepare the Gemini prompt
    prompt = f"""
You are an AI assistant that checks daily work reports.

Analyze these three fields:

Work done: {work_done}
Next steps: {next_steps}
Blockers: {blockers}

Your job:
- Check whether the work description explains what was actually done.
- Check whether the next steps describe a clear future action.
- Check whether blockers are explained, or the employee clearly says there are no blockers.
- Do not invent information.
- If one field needs more details, select only that field.
- If all three fields are sufficiently clear, accept the report.

Return ONLY a valid JSON object with this structure:

{{
    "is_clear": false,
    "field": "work_done",
    "reason": "The work description lacks details.",
    "follow_up_question": "What exactly did you complete?"
}}

For a clear report, use:
{{
    "is_clear": true,
    "field": null,
    "reason": null,
    "follow_up_question": null
}}

The field must be one of:
work_done, next_steps, blockers, or null.

Do not include Markdown or explanations outside the JSON.
"""

    # 3. Send the request to Gemini
    try:
        response = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )
    except Exception as error:
        raise ValueError("Gemini API is currently unavailable.") from error

    # 4. Parse Gemini's JSON response
    text = response.output_text.strip()
    text = text.replace("```json", "")
    text = text.replace("```", "")

    try:
        result = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError("Gemini returned invalid JSON.") from error

    # 5. Validate the response
    if not isinstance(result, dict):
        raise ValueError("Gemini response must be a JSON object.")

    if not isinstance(result.get("is_clear"), bool):
        raise ValueError("Gemini returned an invalid is_clear value.")

    if result["is_clear"]:
        return {
            "is_clear": True,
            "needs_follow_up": False,
            "field": None,
            "reason": None,
            "follow_up_question": None,
        }

    allowed_fields = ["work_done", "next_steps", "blockers"]

    if result.get("field") not in allowed_fields:
        raise ValueError("Gemini returned an unsupported report field.")

    if not isinstance(result.get("follow_up_question"), str) or not result["follow_up_question"].strip():
        raise ValueError("Gemini did not provide a valid follow-up question.")

    return {
        "is_clear": False,
        "needs_follow_up": True,
        "field": result["field"],
        "reason": result.get("reason"),
        "follow_up_question": result["follow_up_question"],
    }

def analyze_urgency(blockers):
    text = blockers.lower()

    for phrase in URGENT_PHRASES:
        if phrase in text:
            return True

    return False

HIGH_PRIORITY_KEYWORDS = [
    "production is down",
    "system is down",
    "security issue",
    "users cannot access",
]

LOW_PRIORITY_KEYWORDS = [
    "documentation",
    "update design",
    "minor improvement",
]


def suggest_task_priority(task_title):
    text = task_title.lower()

    for keyword in HIGH_PRIORITY_KEYWORDS:
        if keyword in text:
            return {
                "priority": "high",
                "reason": f"Task contains critical issue: {keyword}",
            }

    for keyword in LOW_PRIORITY_KEYWORDS:
        if keyword in text:
            return {
                "priority": "low",
                "reason": f"Task appears to be a minor improvement: {keyword}",
            }

    return {
        "priority": "normal",
        "reason": "No critical or low-priority keywords were found.",
    }

def analyze_task_priority(task):
    result = suggest_task_priority(task.title)

    if result["priority"] == task.priority:
        return None

    return result

def create_task_priority_approval(task):
    suggestion = analyze_task_with_gemini(task)

    if suggestion["priority"] == task.priority:
        return None

    approval_request = create_approval_request(
        task_id=task.id,
        proposed_priority=suggestion["priority"],
        reason=suggestion["reason"],
    )

    return approval_request

def test_gemini():
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents="Explain in one simple sentence what an AI assistant does.",
    )

    return response.text

def analyze_task_with_gemini(task):
    prompt = f"""
    You are an AI assistant that analyzes task priorities.

    Analyze the following task:

    Task title: {task.title}
    Current priority: {task.priority}

    Choose one priority using these definitions:

    - low: Minor improvements, documentation updates, or tasks with little impact.
    - normal: Regular tasks that are important but not urgent.
    - high: Critical issues that affect users, production systems, security, or major deadlines.

    If the current priority is correct, keep it.
    If it is incorrect, suggest a better priority.

    Return your answer in JSON format only:

    {{
        "priority": "low, normal, or high",
        "reason": "A short explanation of your decision."
    }}
    """

    try:
        response = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )
    except Exception as error:
        raise ValueError("Gemini API is currently unavailable.") from error

    text = response.output_text.strip()

    text = text.replace("```json", "")
    text = text.replace("```", "")

    return json.loads(text)

def understand_manager_question(question):
    prompt = f"""
    You are an AI assistant that understands manager questions about a team.

    Choose exactly one action based on the manager's question.

    Available actions:
    - get_task_counts: Questions about the number of pending, completed, or in-progress tasks.
    - get_tasks_by_member_name: Questions about tasks assigned to a specific employee.
    - get_today_reports: Questions about what an employee did today, their completed work, next steps, or blockers.
    - get_team_overview: General questions about the team's overall activity and status.

    Important rules:
    - "What did Anna work on today?" means get_today_reports.
    - "What did Anna complete today?" means get_today_reports.
    - "What are Anna's blockers?" means get_today_reports.
    - "What tasks are assigned to Anna?" means get_tasks_by_member_name.
    - Questions about daily work reports must NEVER use get_tasks_by_member_name.

    Manager's question: {question}

    Return JSON only:
    {{
        "action": "one of the available actions",
        "member_name": "team member name or null"
    }}
    """

    try:
        response = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )
    except Exception as error:
        raise ValueError("Gemini API is currently unavailable.") from error

    text = response.output_text.strip()
    text = text.replace("```json", "")
    text = text.replace("```", "").strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("Gemini returned invalid JSON.")

    allowed_actions = {
        "get_task_counts",
        "get_tasks_by_member_name",
        "get_today_reports",
        "get_team_overview",
    }

    if not isinstance(result, dict):
        raise ValueError("Gemini response must be a JSON object.")

    if result.get("action") not in allowed_actions:
        raise ValueError("Gemini returned an unsupported action.")

    if result["action"] == "get_tasks_by_member_name":
        if not isinstance(result.get("member_name"), str) or not result["member_name"].strip():
            raise ValueError("A valid member name is required.")

        member_exists = TeamMember.objects.filter(
            name__iexact=result["member_name"].strip()
        ).exists()

        if not member_exists:
            raise ValueError("This team member does not exist.")
    
    return result 

def answer_manager_question(question):
    result = understand_manager_question(question)

    if result["action"] == "get_task_counts":
        data = get_task_counts()

        prompt = f"""
        You are an AI operations assistant.

        Answer the manager's question using this database information:

        {data}

        Manager's question: {question}

        Give a short and clear answer.
        Do not invent information.
        """

        response = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )

        return response.output_text.strip()
    
    elif result["action"] == "get_tasks_by_member_name":
        member_name = result["member_name"]
        data = get_tasks_by_member_name(member_name)

        prompt = f"""
        You are an AI operations assistant.

        Here are the tasks assigned to {member_name}:

        {data}

        Answer the manager's question using this information.
        Give a short and clear answer.
        If there are no tasks, say so.
        Do not invent information.
        """

        response = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )

        return response.output_text.strip()

    elif result["action"] == "get_today_reports":
        data = get_today_reports()

        prompt = f"""
        You are an AI operations assistant.

        Here are today's team reports:

        {data}

        Focus on blockers reported by team members.
        Identify who has blockers and describe them.
        If nobody has blockers, say so.
        Do not invent information.
        """

        response = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )

        return response.output_text.strip()

    elif result["action"] == "get_team_overview":
        task_data = get_task_counts()
        report_data = get_today_reports()

        prompt = f"""
        You are an AI operations assistant.

        Task statistics:
        {task_data}

        Today's team reports:
        {report_data}

        Give the manager a full team overview.
        Include:
        - Task statistics
        - Team members' work
        - Next steps
        - Blockers

        If there are no reports, say so.
        Do not invent information.
        """

        response = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )

        return response.output_text.strip()

    return "I cannot answer this question yet."

