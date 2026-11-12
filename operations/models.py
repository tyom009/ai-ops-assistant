from django.db import models

# Create your models here.

class TeamMember(models.Model):
    name = models.CharField(max_length=100)
    telegram_user_id = models.BigIntegerField(
        unique=True,
        null=True,
        blank=True,
    )
    is_manager = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Task(models.Model):
    STATUS_CHOICES = [
        ("pending", "Not started"),
        ("in_progress", "In progress"),
        ("completed", "Completed"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
    ]

    title = models.CharField(max_length=200)
    assigned_to = models.ForeignKey(
        TeamMember,
        on_delete=models.PROTECT,
        related_name="tasks",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending", 
    )
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default="normal",
    )

    def __str__(self):
        return self.title


class DailyReport(models.Model):
    member = models.ForeignKey(
        TeamMember,
        on_delete=models.PROTECT,
        related_name="daily_reports",
    )
    report_date = models.DateField()
    work_done = models.TextField()
    next_steps = models.TextField()
    blockers = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["member", "report_date"],
                name="unique_daily_report_per_member",
            )
        ]

class ApprovalRequest(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="approval_requests",
    )

    proposed_priority = models.CharField(
        max_length=10,
        choices=Task.PRIORITY_CHOICES,
    )

    reason = models.TextField()

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default="pending",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Approval request for {self.task.title} ({self.status})"
