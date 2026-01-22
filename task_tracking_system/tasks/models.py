from django.db import models
from django.conf import settings
from django.utils import timezone

# Create your models here.
class app_users(models.Model):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email_id = models.EmailField(unique=True)
    password = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    two_factor_enabled = models.BooleanField(default=False)
    otp_code = models.CharField(max_length=8, blank=True, null=True)
    otp_created_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Tasks(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    # status = models.CharField(max_length=50)
    STATUS_TODO = 'todo'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_REVIEW = 'review'
    STATUS_DONE = 'done'

    STATUS_CHOICES = [
        (STATUS_TODO, 'Todo'),
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_REVIEW, 'Review'),
        (STATUS_DONE, 'Done'),
    ]

    PRIORITY_LOW = 'low'
    PRIORITY_MEDIUM = 'medium'
    PRIORITY_HIGH = 'high'
    PRIORITY_URGENT = 'urgent'
    PRIORITY_CRITICAL = 'critical'

    PRIORITY_CHOICES = [
        (PRIORITY_LOW, 'Low Priority'),
        (PRIORITY_MEDIUM, 'Medium Priority'),
        (PRIORITY_HIGH, 'High Priority'),
        (PRIORITY_URGENT, 'Urgent'),
        (PRIORITY_CRITICAL, 'Critical'),
    ]

    TASK_TYPE_TASK = 'task'
    TASK_TYPE_STORY = 'story'
    TASK_TYPE_DEFECT = 'defect'
    TASK_TYPE_SUBTASK = 'subtask'

    TASK_TYPE_CHOICES = [
        (TASK_TYPE_TASK, 'Task'),
        (TASK_TYPE_STORY, 'Story'),
        (TASK_TYPE_DEFECT, 'Defect'),
        (TASK_TYPE_SUBTASK, 'Subtask'),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_TODO)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM)
    task_type = models.CharField(max_length=20, choices=TASK_TYPE_CHOICES, default=TASK_TYPE_TASK)
    assigned_to = models.ForeignKey(app_users, on_delete=models.CASCADE, related_name='tasks')
    project = models.ForeignKey('Project', null=True, blank=True, on_delete=models.SET_NULL, related_name='tasks')
    deadline = models.DateTimeField(null=True, blank=True)
    is_archived = models.BooleanField(default=False)
    archive_reason = models.TextField(blank=True, null=True, help_text="Reason for archiving this task")
    
    # Relationships for Story/Defect/Subtask
    parent_story = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='subtasks', limit_choices_to={'task_type': TASK_TYPE_STORY})
    linked_story = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='defects', limit_choices_to={'task_type': TASK_TYPE_STORY})
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    def get_task_icon(self):
        """Return icon for task type"""
        icons = {
            self.TASK_TYPE_TASK: '📌',
            self.TASK_TYPE_STORY: '📖',
            self.TASK_TYPE_DEFECT: '🐛',
            self.TASK_TYPE_SUBTASK: '↳',
        }
        return icons.get(self.task_type, '📌')

    @property
    def is_overdue(self):
        """Check if task is past deadline and not done"""
        if self.deadline and timezone.now() > self.deadline and self.status != self.STATUS_DONE:
            return True
        return False

class Project(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_projects')
    members = models.ManyToManyField(app_users, blank=True, related_name='projects')
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class TaskComment(models.Model):
    """Model for task comments"""
    task = models.ForeignKey(Tasks, on_delete=models.CASCADE, related_name='comments')
    commented_by = models.ForeignKey(app_users, on_delete=models.CASCADE, related_name='task_comments')
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Comment by {self.commented_by} on {self.task.title}"

class TaskHistory(models.Model):
    """Model for task audit logs/history"""
    task = models.ForeignKey(Tasks, on_delete=models.CASCADE, related_name='history')
    user = models.ForeignKey(app_users, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.task.title} - {self.action}"