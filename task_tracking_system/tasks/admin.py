from django.contrib import admin

from .models import Tasks, app_users, Project, TaskComment

# Register your models here.
admin.site.register(app_users)
admin.site.register(Tasks)
admin.site.register(Project)
admin.site.register(TaskComment)