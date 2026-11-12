from django.test import TestCase

from django.utils import timezone
from operations.models import DailyReport
from operations.services import save_daily_report
from operations.models import TeamMember, Task, ApprovalRequest
from operations.services import (
    get_high_priority_tasks,
    get_pending_tasks,
    get_tasks_for_member,
    get_team_status,
    create_approval_request,
    count_tasks_for_member,
    approve_request,
    reject_request,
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

class GetTeamStatusTest(TestCase):

    def test_returns_correct_team_statistics(self):
        anna = TeamMember.objects.create(name="Anna")
        david = TeamMember.objects.create(name="David")

        Task.objects.create(
            title="Pending task",
            assigned_to=anna,
            status="pending",
            priority="high",
        )

        Task.objects.create(
            title="In progress task",
            assigned_to=anna,
            status="in_progress",
            priority="normal",
        )

        Task.objects.create(
            title="Completed task",
            assigned_to=david,
            status="completed",
            priority="normal",
        )

        result = get_team_status()

        self.assertEqual(result["total_members"], 2)
        self.assertEqual(result["total_tasks"], 3)
        self.assertEqual(result["pending"], 1)
        self.assertEqual(result["in_progress"], 1)
        self.assertEqual(result["completed"], 1)
        self.assertEqual(result["high_priority"], 1)

class CreateApprovalRequestTest(TestCase):

    def test_creates_approval_request_without_changing_task(self):
        member = TeamMember.objects.create(
            name="Anna",
            telegram_user_id=123456,
        )

        task = Task.objects.create(
            title="Prepare weekly report",
            assigned_to=member,
            priority="normal",
        )

        approval_request = create_approval_request(
            task_id=task.id,
            proposed_priority="high",
            reason="The deadline is very close.",
        )

        task.refresh_from_db()

        self.assertEqual(approval_request.status, "pending")
        self.assertEqual(approval_request.proposed_priority, "high")
        self.assertEqual(task.priority, "normal")

class ApproveRequestTest(TestCase):

    def test_approves_request_and_changes_task_priority(self):
        member = TeamMember.objects.create(
            name="Anna",
            telegram_user_id=123456,
        )

        task = Task.objects.create(
            title="Fix login problem",
            assigned_to=member,
            priority="low",
        )

        approval_request = ApprovalRequest.objects.create(
            task=task,
            proposed_priority="high",
            reason="Users cannot log in.",
        )

        result = approve_request(approval_request.id)

        task.refresh_from_db()
        approval_request.refresh_from_db()

        self.assertTrue(result)
        self.assertEqual(task.priority, "high")
        self.assertEqual(approval_request.status, "approved")

    def test_cannot_approve_request_twice(self):
        member = TeamMember.objects.create(name="Anna")

        task = Task.objects.create(
            title="Fix login problem",
            assigned_to=member,
            priority="low",
        )

        approval_request = ApprovalRequest.objects.create(
            task=task,
            proposed_priority="high",
            reason="Users cannot log in.",
            status="approved",
        )

        result = approve_request(approval_request.id)

        task.refresh_from_db()

        self.assertFalse(result)
        self.assertEqual(task.priority, "low")

class RejectRequestTest(TestCase):

    def test_rejects_request_without_changing_task_priority(self):
        member = TeamMember.objects.create(name="Anna")

        task = Task.objects.create(
            title="Fix login problem",
            assigned_to=member,
            priority="low",
        )

        approval_request = ApprovalRequest.objects.create(
            task=task,
            proposed_priority="high",
            reason="Users cannot log in.",
        )

        result = reject_request(approval_request.id)

        task.refresh_from_db()
        approval_request.refresh_from_db()

        self.assertTrue(result)
        self.assertEqual(approval_request.status, "rejected")
        self.assertEqual(task.priority, "low")

    def test_cannot_reject_request_twice(self):
        member = TeamMember.objects.create(name="Anna")

        task = Task.objects.create(
            title="Fix login problem",
            assigned_to=member,
            priority="low",
        )

        approval_request = ApprovalRequest.objects.create(
            task=task,
            proposed_priority="high",
            reason="Users cannot log in.",
            status="rejected",
        )

        result = reject_request(approval_request.id)

        self.assertFalse(result)
        self.assertEqual(approval_request.status, "rejected")