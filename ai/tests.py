from django.test import SimpleTestCase, TestCase

from .services import (
    analyze_report,
    analyze_urgency,
    suggest_task_priority,
    analyze_task_priority,
    create_task_priority_approval,
)

from operations.models import TeamMember, Task, ApprovalRequest

class AnalyzeReportTests(SimpleTestCase):

    def test_clear_report(self):
        result = analyze_report(
            work_done="Finished the API integration",
            next_steps="Test the API tomorrow",
            blockers="No blockers"
        )

        self.assertTrue(result["is_clear"])
        self.assertFalse(result["needs_follow_up"])

    def test_empty_work_done(self):
        result = analyze_report(
            work_done="",
            next_steps="Test the API tomorrow",
            blockers="No blockers"
        )

        self.assertFalse(result["is_clear"])
        self.assertTrue(result["needs_follow_up"])
        self.assertEqual(result["field"], "work_done")

    def test_vague_work_done(self):
        result = analyze_report(
            work_done="worked",
            next_steps="Test the API tomorrow",
            blockers="No blockers"
        )

        self.assertFalse(result["is_clear"])
        self.assertTrue(result["needs_follow_up"])
        self.assertEqual(result["field"], "work_done")

    def test_empty_next_steps(self):
        result = analyze_report(
            work_done="Finished the API integration",
            next_steps="",
            blockers="No blockers"
        )

        self.assertFalse(result["is_clear"])
        self.assertTrue(result["needs_follow_up"])
        self.assertEqual(result["field"], "next_steps")

    def test_vague_next_steps(self):
        result = analyze_report(
            work_done="Finished the API integration",
            next_steps="continue",
            blockers="No blockers"
        )

        self.assertFalse(result["is_clear"])
        self.assertTrue(result["needs_follow_up"])
        self.assertEqual(result["field"], "next_steps")

    def test_vague_blockers(self):
        result = analyze_report(
            work_done="Finished the API integration",
            next_steps="Test the API tomorrow",
            blockers="problems"
        )

        self.assertFalse(result["is_clear"])
        self.assertTrue(result["needs_follow_up"])
        self.assertEqual(result["field"], "blockers")

class AnalyzeUrgencyTests(SimpleTestCase):

    def test_detects_urgent_blocker(self):
        result = analyze_urgency(
            "Production is down. Users cannot access the system."
        )

        self.assertTrue(result)

    def test_normal_blocker_is_not_urgent(self):
        result = analyze_urgency(
            "Waiting for feedback from the design team."
        )

        self.assertFalse(result)


class SuggestTaskPriorityTest(TestCase):

    def test_suggests_high_priority(self):
        result = suggest_task_priority(
            "Production is down and users cannot access the system"
        )

        self.assertEqual(result["priority"], "high")

    def test_suggests_low_priority(self):
        result = suggest_task_priority(
            "Update documentation with a minor improvement"
        )

        self.assertEqual(result["priority"], "low")

    def test_suggests_normal_priority(self):
        result = suggest_task_priority(
            "Prepare the weekly report"
        )

        self.assertEqual(result["priority"], "normal")

from operations.models import TeamMember, Task


class AnalyzeTaskPriorityTest(TestCase):

    def test_returns_suggestion_when_priority_is_different(self):
        member = TeamMember.objects.create(name="Anna")

        task = Task.objects.create(
            title="Production is down",
            assigned_to=member,
            priority="normal",
        )

        result = analyze_task_priority(task)

        self.assertIsNotNone(result)
        self.assertEqual(result["priority"], "high")

    def test_returns_none_when_priority_is_the_same(self):
        member = TeamMember.objects.create(name="Anna")

        task = Task.objects.create(
            title="Production is down",
            assigned_to=member,
            priority="high",
        )

        result = analyze_task_priority(task)

        self.assertIsNone(result)

class CreateTaskPriorityApprovalTest(TestCase):

    def test_creates_approval_request(self):
        member = TeamMember.objects.create(name="Anna")

        task = Task.objects.create(
            title="Production is down",
            assigned_to=member,
            priority="normal",
        )

        request = create_task_priority_approval(task)

        self.assertIsNotNone(request)
        self.assertEqual(request.proposed_priority, "high")
        self.assertEqual(request.status, "pending")

        # The task priority must not change automatically.
        task.refresh_from_db()
        self.assertEqual(task.priority, "normal")

    def test_does_not_create_request_when_priority_is_same(self):
        member = TeamMember.objects.create(name="Anna")

        task = Task.objects.create(
            title="Production is down",
            assigned_to=member,
            priority="high",
        )

        request = create_task_priority_approval(task)

        self.assertIsNone(request)
        self.assertEqual(ApprovalRequest.objects.count(), 0)