from django.test import TestCase

from operations.models import TeamMember, Task
from operations.services import (
    get_high_priority_tasks,
    get_pending_tasks,
    get_tasks_for_member,
)
from operations.services import count_tasks_for_member

class GetPendingTasksTest(TestCase):

    def test_returns_only_pending_tasks(self):
        anna = TeamMember.objects.create(name="Anna")

        Task.objects.create(
            title="Pending task",
            assigned_to=anna,
            status="pending",
        )

        Task.objects.create(
            title="Completed task",
            assigned_to=anna,
            status="completed",
        )

        result = get_pending_tasks()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title"], "Pending task")
        self.assertEqual(result[0]["assigned_to"], "Anna")


class GetHighPriorityTasksTest(TestCase):
    def test_returns_only_high_priority_tasks(self):
        anna = TeamMember.objects.create(name="Anna")

        Task.objects.create(
            title="Urgent task",
            assigned_to=anna,
            priority="high",
        )

        Task.objects.create(
            title="Normal task",
            assigned_to=anna,
            priority="normal",
        )

        result = get_high_priority_tasks()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title"], "Urgent task")


class GetTasksForMemberTest(TestCase):
    def test_returns_only_the_selected_members_tasks(self):
        anna = TeamMember.objects.create(name="Anna")
        david = TeamMember.objects.create(name="David")

        Task.objects.create(
            title="Anna's task",
            assigned_to=anna,
        )

        Task.objects.create(
            title="David's task",
            assigned_to=david,
        )

        result = get_tasks_for_member("Anna")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title"], "Anna's task")
        self.assertEqual(result[0]["assigned_to"], "Anna")

class CountTasksForMemberTest(TestCase):
    def test_counts_tasks_for_selected_member(self):
        anna = TeamMember.objects.create(name="Anna")
        david = TeamMember.objects.create(name="David")

        Task.objects.create(
            title="Anna's first task",
            assigned_to=anna,
        )

        Task.objects.create(
            title="Anna's second task",
            assigned_to=anna,
        )

        Task.objects.create(
            title="David's task",
            assigned_to=david,
        )

        result = count_tasks_for_member("Anna")

        self.assertEqual(result, 2)