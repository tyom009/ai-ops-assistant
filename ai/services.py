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