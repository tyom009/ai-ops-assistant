from django.contrib import admin

from .models import TeamMember, Task, DailyReport

admin.site.register(TeamMember)
admin.site.register(Task)
admin.site.register(DailyReport)


# Register your models here.
