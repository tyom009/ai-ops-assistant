from django.contrib import admin

from .models import TeamMember, Task, DailyReport, ApprovalRequest

admin.site.register(TeamMember)
admin.site.register(Task)
admin.site.register(DailyReport)
admin.site.register(ApprovalRequest)

# Register your models here.
