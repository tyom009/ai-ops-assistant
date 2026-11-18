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
    "system is down",
    "critical",
    "users cannot access",
]

def analyze_report(work_done, next_steps, blockers):
    if not work_done.strip():
        return {
            "is_clear": False,
            "needs_follow_up": True,
            "field": "work_done",
            "reason": "Work description is empty.",
        }

    if work_done.lower().strip() in VAGUE_WORK_ANSWERS:
        return {
            "is_clear": False,
            "needs_follow_up": True,
            "field": "work_done",
            "reason": "Work description is too vague.",
        }

    if not next_steps.strip():
        return {
            "is_clear": False,
            "needs_follow_up": True,
            "field": "next_steps",
            "reason": "Next steps are empty.",
        }

    if next_steps.lower().strip() in VAGUE_NEXT_STEP_ANSWERS:
        return {
            "is_clear": False,
            "needs_follow_up": True,
            "field": "next_steps",
            "reason": "Next steps are too vague.",
        }

    if not blockers.strip():
        return {
            "is_clear": False,
            "needs_follow_up": True,
            "field": "blockers",
            "reason": "Blocker description is empty.",
        }

    if blockers.lower().strip() in VAGUE_BLOCKER_ANSWERS:
        return {
            "is_clear": False,
            "needs_follow_up": True,
            "field": "blockers",
            "reason": "Blocker description is too vague.",
        }

    return {
        "is_clear": True,
        "needs_follow_up": False,
        "field": None,
        "reason": None,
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
    You are an assistant that understands questions about team tasks.

    Choose the correct action for the manager's question.

    Available actions:
    - get_task_counts
    - get_tasks_by_member_name
    - get_today_reports
    - get_team_overview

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

