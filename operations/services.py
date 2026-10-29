from operations.models import Task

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

def get_tasks_for_member(member_name):
    tasks = Task.objects.filter(assigned_to__name=member_name)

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