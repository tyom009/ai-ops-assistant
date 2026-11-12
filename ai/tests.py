from django.test import SimpleTestCase
from .services import analyze_report, analyze_urgency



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