from django.utils import timezone
from operations.models import Task, TeamMember, DailyReport

def get_pending_tasks():
    tasks = Task.objects.filter(status="pending")

    return [
        {
            "title": task.title,
            "assigned_to": task.assigned_to.name,
            "priority": task.priority,
        }
        for task in tasks
    ]

def get_tasks_for_member(telegram_user_id):
    tasks = Task.objects.filter(
        assigned_to__telegram_user_id=telegram_user_id
    )

    return [
        {
            "title": task.title,
            "assigned_to": task.assigned_to.name,
            "status": task.status,
            "priority": task.priority,
        }
        for task in tasks
    ]

def count_tasks_for_member(member_name):
    return Task.objects.filter(assigned_to__name=member_name).count()

def get_high_priority_tasks():
    tasks = Task.objects.filter(priority="high")

    return [
        {
            "title": task.title,
            "assigned_to": task.assigned_to.name,
            "status": task.status,
            "priority": task.priority,
        }
        for task in tasks
    ]

def save_daily_report(telegram_user_id, work_done, next_steps, blockers):
    try:
        member = TeamMember.objects.get(
            telegram_user_id=telegram_user_id
        )
    except TeamMember.DoesNotExist:
        return "member_not_found", None

    report_date = timezone.localdate()

    existing_report = DailyReport.objects.filter(
        member=member,
        report_date=report_date,
    ).first()

    if existing_report:
        return "already_exists", None

    report = DailyReport.objects.create(
        member=member,
        report_date=report_date,
        work_done=work_done,
        next_steps=next_steps,
        blockers=blockers,
    )

    return "created", report