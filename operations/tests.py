from django.test import TestCase

from django.utils import timezone
from operations.models import DailyReport
from operations.services import save_daily_report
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
        anna = TeamMember.objects.create(
            name="Anna",
            telegram_user_id=123456789,
        )
        david = TeamMember.objects.create(
            name="David",
            telegram_user_id=987654321,
        )

        Task.objects.create(
            title="Anna's task",
            assigned_to=anna,
        )

        Task.objects.create(
            title="David's task",
            assigned_to=david,
        )

        result = get_tasks_for_member(123456789)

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

class SaveDailyReportTest(TestCase):

    def test_creates_new_daily_report(self):
        member = TeamMember.objects.create(
            name="Anna",
            telegram_user_id=123456789,
        )

        status, report = save_daily_report(
            telegram_user_id=123456789,
            work_done="Finished database models",
            next_steps="Connect Telegram with Django",
            blockers="No problems",
        )

        self.assertEqual(status, "created")
        self.assertIsNotNone(report)

        self.assertEqual(report.member, member)
        self.assertEqual(report.work_done, "Finished database models")
        self.assertEqual(report.next_steps, "Connect Telegram with Django")
        self.assertEqual(report.blockers, "No problems")

    def test_rejects_duplicate_daily_report(self):
        member = TeamMember.objects.create(
            name="Anna",
            telegram_user_id=123456789,
        )

        DailyReport.objects.create(
            member=member,
            report_date=timezone.localdate(),
            work_done="First report",
            next_steps="Next steps",
            blockers="No problems",
        )

        status, report = save_daily_report(
            telegram_user_id=123456789,
            work_done="Second report",
            next_steps="More work",
            blockers="No problems",
        )

        self.assertEqual(status, "already_exists")
        self.assertIsNone(report)

        self.assertEqual(
            DailyReport.objects.filter(
                member=member,
                report_date=timezone.localdate(),
            ).count(),
            1,
        )

    def test_returns_member_not_found_for_unknown_telegram_id(self):
        status, report = save_daily_report(
            telegram_user_id=999999999,
            work_done="Some work",
            next_steps="Some steps",
            blockers="None",
        )

        self.assertEqual(status, "member_not_found")
        self.assertIsNone(report)
        self.assertEqual(DailyReport.objects.count(), 0)