from django.utils import timezone
from operations.models import Task, TeamMember, DailyReport, ApprovalRequest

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

def get_team_status():
    return {
        "total_members": TeamMember.objects.count(),
        "total_tasks": Task.objects.count(),
        "pending": Task.objects.filter(status="pending").count(),
        "in_progress": Task.objects.filter(status="in_progress").count(),
        "completed": Task.objects.filter(status="completed").count(),
        "high_priority": Task.objects.filter(priority="high").count(),
    }

def create_approval_request(task_id, proposed_priority, reason):
    task = Task.objects.get(id=task_id)

    approval_request = ApprovalRequest.objects.create(
        task=task,
        proposed_priority=proposed_priority,
        reason=reason,
    )

    return approval_request

def approve_request(request_id):
    approval_request = ApprovalRequest.objects.get(id=request_id)

    if approval_request.status != "pending":
        return False

    task = approval_request.task
    task.priority = approval_request.proposed_priority
    task.save()

    approval_request.status = "approved"
    approval_request.save()

    return True

def reject_request(request_id):
    approval_request = ApprovalRequest.objects.get(id=request_id)

    if approval_request.status != "pending":
        return False

    approval_request.status = "rejected"
    approval_request.save()

    return True

def get_manager():
    try:
        manager = TeamMember.objects.get(is_manager=True)
    except TeamMember.DoesNotExist:
        return None

    return manager

def count_pending_tasks():
    return Task.objects.filter(status="pending").count()

def count_completed_tasks():
    return Task.objects.filter(status="completed").count()

def count_in_progress_tasks():
    return Task.objects.filter(status="in_progress").count()

def get_task_counts():
    return {
        "pending": count_pending_tasks(),
        "completed": count_completed_tasks(),
        "in_progress": count_in_progress_tasks(),
    }

def get_tasks_by_member_name(member_name):
    tasks = Task.objects.filter(
        assigned_to__name__iexact=member_name
    )

    return [
        {
            "title": task.title,
            "status": task.status,
            "priority": task.priority,
        }
        for task in tasks
    ]

def get_today_reports():
    today = timezone.localdate()

    reports = DailyReport.objects.filter(report_date=today).select_related("member")

    return [
        {
            "member": report.member.name,
            "work_done": report.work_done,
            "next_steps": report.next_steps,
            "blockers": report.blockers,
        }
        for report in reports
    ]