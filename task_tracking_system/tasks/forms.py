from django import forms
from .models import Project, app_users, Tasks


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'required': True}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }


class AssignProjectForm(forms.Form):
    members = forms.ModelMultipleChoiceField(queryset=app_users.objects.all(), required=False, widget=forms.CheckboxSelectMultiple())


class TaskForm(forms.ModelForm):
    class Meta:
        model = Tasks
        fields = ['title', 'description', 'status', 'task_type', 'priority', 'assigned_to', 'linked_story', 'deadline']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'title': forms.TextInput(attrs={'placeholder': 'Task title'}),
            'task_type': forms.Select(attrs={'class': 'form-control'}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
            'linked_story': forms.Select(attrs={'class': 'form-control'}),
            'deadline': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Filter linked_story to only show stories
        self.fields['linked_story'].queryset = Tasks.objects.filter(task_type=Tasks.TASK_TYPE_STORY)
        self.fields['linked_story'].required = False
        # Only show linked_story field when task_type is 'defect'
        self.fields['linked_story'].widget.attrs['class'] = 'linked-story-field'


class SubtaskForm(forms.ModelForm):
    class Meta:
        model = Tasks
        fields = ['title', 'description', 'status', 'priority', 'assigned_to', 'deadline']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'title': forms.TextInput(attrs={'placeholder': 'Subtask title'}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
            'deadline': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
        }
