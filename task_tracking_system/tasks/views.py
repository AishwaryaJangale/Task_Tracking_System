from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.views.decorators.http import require_POST

from django.urls import reverse_lazy
from django.contrib import messages
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView, TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin
from .forms import TaskForm
from django.db.models import Count

import random
from datetime import timedelta
from django.utils import timezone
import logging

from .models import Tasks, app_users, Project, TaskHistory
from .forms import ProjectForm, AssignProjectForm
from django.contrib.auth import authenticate, login, logout
# Create your views here.

@login_required(login_url='tasks:login')
def home(request):
    is_manager = request.user.groups.filter(name="Manager").exists() or request.user.is_superuser
    current_user = None
    if request.user and request.user.email:
        current_user = app_users.objects.filter(email_id=request.user.email).first()
    
    # Overall stats
    if is_manager:
        all_tasks = Tasks.objects.all().order_by('-created_at')
    else:
        # User group: View own task statistics
        if current_user:
            all_tasks = Tasks.objects.filter(assigned_to=current_user).order_by('-created_at')
        else:
            all_tasks = Tasks.objects.none()

    total_tasks = all_tasks.count()
    completed = all_tasks.filter(status=Tasks.STATUS_DONE).count()
    in_progress = all_tasks.filter(status=Tasks.STATUS_IN_PROGRESS).count()
    pending = all_tasks.filter(status=Tasks.STATUS_TODO).count()
    
    # Recent tasks (last 5)
    recent_tasks = all_tasks[:5]
    
    # User's assigned tasks
    user_assigned_tasks = []
    if current_user:
        user_assigned_tasks = Tasks.objects.filter(assigned_to=current_user, is_archived=False).order_by('-created_at')[:5]
    
    # Project overview
    total_projects = Project.objects.count()
    active_projects = Project.objects.filter(is_archived=False).count()
    archived_projects = Project.objects.filter(is_archived=True).count()
    recent_projects = Project.objects.all().order_by('-created_at')[:5]
    
    # Team members count
    total_users = app_users.objects.count()
    
    context = {
        "is_manager": is_manager,
        "total_tasks": total_tasks,
        "completed": completed,
        "in_progress": in_progress,
        "pending": pending,
        "recent_tasks": recent_tasks,
        "user_assigned_tasks": user_assigned_tasks,
        "total_projects": total_projects,
        "active_projects": active_projects,
        "archived_projects": archived_projects,
        "recent_projects": recent_projects,
        "total_users": total_users,
    }
    return render(request, 'home.html', context)


def signup_view(request):
    # Use the unified manage_user view in 'register' mode
    return manage_user(request, mode='register')
    

    #     # Validation
    #     # Create user
    #     user = User.objects.create_user(username=user_name, email=email, password=password1)
    #     user.save()
    #     messages.success(request, "Account created successfully! You can log in now.")
    #     return redirect('tasks:login')

    # return render(request, 'signup.html')

    # if request.method == 'POST':
    #     form = UserCreationForm(request.POST or None)
    #     if form.is_valid():
    #         form.save()
    #         # return redirect('tasks:login_view')
    #     else:
    #         form = UserCreationForm()
    #     return render(request, 'signup.html', {'form': form})
    # else:
    #     form = UserCreationForm()
    #     return render(request, 'signup.html', {'form': form})


    # form = UserCreationForm()
    # context = {'form': form}
    # return render(request, 'signup.html', context)
    # if request.method == 'POST':
    #     first_name = request.POST.get('first_name')
    #     last_name = request.POST.get('last_name')
    #     email_id = request.POST.get('email_id')
    #     password1 = request.POST.get('password1')
    #     password2 = request.POST.get('password2')


        # # Validate required fields
        # if not all([first_name, last_name, email_id]):
        #     return render(request, 'signup.html', {'error': 'All required fields must be filled.'})

        # # Check if email or global_id already exists
        # if app_users.objects.filter(email_id=email_id).exists():
        #     return render(request, 'signup.html', {'error': 'Email already registered.'})


        # Create new employee
        # try:
        #     app_users.objects.create(
        #         first_name=first_name,
        #         last_name=last_name,
        #         email_id=email_id,
        #     )

        #     return redirect('home')  # Redirect to home after successful registration
        # except Exception as e:
        #     return render(request, 'signup.html', {'error': f'Registration failed: {str(e)}'})

    # GET request - show registration form
    # return render(request, 'signup.html')




def login_view(request):
    if request.method == 'POST':
        # The form uses a single field that accepts either email or username
        identifier = request.POST.get('username') or request.POST.get('email') or request.POST.get('email_id')
        password = request.POST.get('password')

        if not identifier or not password:
            messages.error(request, "Username/email and password are required")
            return render(request, 'login.html')

        # First try to authenticate treating identifier as username
        user = authenticate(request, username=identifier, password=password)
        if user is None:
            # If that failed, and identifier looks like an email, try resolving to a username
            if '@' in identifier:
                user_obj = User.objects.filter(email=identifier).first()
                if user_obj:
                    user = authenticate(request, username=user_obj.username, password=password)

        if user is not None:
            # Check app_users for 2FA
            app_user = app_users.objects.filter(email_id=user.email).first()
            if app_user and getattr(app_user, 'two_factor_enabled', False):
                # generate OTP, save it on app_user, send via email (or SMS), then require verification
                try:
                    code = str(random.randint(100000, 999999))
                    app_user.otp_code = code
                    app_user.otp_created_at = timezone.now()
                    app_user.save()

                    # Send OTP to the user's email. This uses Django's email backend.
                    if not user.email:
                        raise ValueError('User has no email address configured')
                    subject = "Your login OTP"
                    message = f"Your login OTP is {code}"
                    # use user.email_user (uses DEFAULT_FROM_EMAIL)
                    user.email_user(subject, message)

                    # For development: always print the OTP to the console as a fallback
                    print(f"[DEV] OTP for {user.email}: {code}")

                    # store pending user id in session and redirect to otp verify page
                    request.session['pending_2fa_user_id'] = user.id
                    return redirect('tasks:verify_otp')
                except Exception as e:
                    logging.exception('Failed to initiate 2FA')
                    # Print OTP to console for development so login can proceed manually
                    try:
                        print(f"[DEV] OTP for {user.email}: {code}")
                    except Exception:
                        pass
                    # Still allow the user to continue to OTP verification (dev fallback)
                    request.session['pending_2fa_user_id'] = user.id
                    messages.warning(request, f'Could not send OTP via email ({e}). OTP printed to console for development.')
                    return redirect('tasks:verify_otp')
            else:
                login(request, user)
                messages.success(request, "Logged in successfully!")
                return redirect('tasks:home')
        else:
            messages.error(request, "Invalid username/email or password")
            return render(request, 'login.html')

    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('tasks:login')


@login_required(login_url='tasks:login')
def my_tasks(request):
    # Find corresponding app_users record by email
    tasks = []
    priority_tasks = []
    upcoming_tasks = []
    overdue_tasks = []
    pending_tasks = []
    
    if request.user and request.user.email:
        assigned_user = app_users.objects.filter(email_id=request.user.email).first()
        if assigned_user:
            all_tasks = Tasks.objects.filter(assigned_to=assigned_user, is_archived=False).order_by('-created_at')
            
            # Sort by priority: critical > urgent > high > medium > low
            priority_order = {'critical': 0, 'urgent': 1, 'high': 2, 'medium': 3, 'low': 4}
            tasks = sorted(all_tasks, key=lambda x: priority_order.get(x.priority, 5))
            
            # Categorize tasks based on status
            from datetime import timedelta
            from django.utils import timezone
            
            now = timezone.now()
            week_ago = now - timedelta(days=7)
            
            for task in all_tasks:
                # Priority tasks - created in last 7 days
                if task.created_at >= week_ago and task.status != Tasks.STATUS_DONE:
                    priority_tasks.append(task)
                # Upcoming tasks - in progress status
                if task.status == Tasks.STATUS_IN_PROGRESS:
                    upcoming_tasks.append(task)
                # Overdue tasks
                if task.is_overdue:
                    overdue_tasks.append(task)
                # Pending tasks - review status
                if task.status == Tasks.STATUS_REVIEW:
                    pending_tasks.append(task)
    
    context = {
        'tasks': tasks,
        'priority_tasks': priority_tasks,
        'upcoming_tasks': upcoming_tasks,
        'overdue_tasks': overdue_tasks,
        'pending_tasks': pending_tasks,
    }
    return render(request, 'my_tasks.html', context)


@login_required(login_url='tasks:login')
def all_tasks(request):
    is_manager = request.user.groups.filter(name="Manager").exists() or request.user.is_superuser
    
    if is_manager:
        tasks = Tasks.objects.filter(is_archived=False).order_by('-created_at')
    else:
        # User group: View only tasks assigned to them
        if request.user.email:
            current_user = app_users.objects.filter(email_id=request.user.email).first()
            if current_user:
                tasks = Tasks.objects.filter(assigned_to=current_user, is_archived=False).order_by('-created_at')
            else:
                tasks = []
        else:
            tasks = []

    # Sort by priority: critical > urgent > high > medium > low
    priority_order = {'critical': 0, 'urgent': 1, 'high': 2, 'medium': 3, 'low': 4}
    tasks = sorted(tasks, key=lambda x: priority_order.get(x.priority, 5))
    employees = app_users.objects.all()
    return render(request, 'all_tasks.html', {'tasks': tasks, 'employees': employees})


@login_required(login_url='tasks:login')
def task_detail_panel(request, task_id):
    """Get task details for side panel view (AJAX endpoint)"""
    from .models import TaskComment
    task = get_object_or_404(Tasks, pk=task_id)
    current_user = None
    if request.user and request.user.email:
        current_user = app_users.objects.filter(email_id=request.user.email).first()
    
    if request.method == 'POST':
        # Handle adding comments via AJAX
        content = request.POST.get('content', '').strip()
        if content and current_user:
            TaskComment.objects.create(
                task=task,
                commented_by=current_user,
                content=content
            )
            return JsonResponse({'status': 'success', 'message': 'Comment added'})
        return JsonResponse({'status': 'error', 'message': 'Invalid comment'}, status=400)
    
    # GET request - return task details
    comments = task.comments.all()
    history = task.history.all().order_by('-created_at')
    context = {
        'task': task,
        'comments': comments,
        'history': history,
        'current_user': current_user,
    }
    return render(request, 'task_detail_panel.html', context)


def add_task(request):
    emp = app_users.objects.all()
    stories = Tasks.objects.filter(task_type=Tasks.TASK_TYPE_STORY, is_archived=False)
    
    # Get current user's app_users record
    current_user = None
    is_manager = request.user.groups.filter(name="Manager").exists() or request.user.is_superuser
    if request.user and request.user.email:
        current_user = app_users.objects.filter(email_id=request.user.email).first()
    
    if request.method == 'POST':
        new_title = request.POST.get('title')
        new_description = request.POST.get('description')
        new_status = request.POST.get('status')
        new_assignee = request.POST.get('assigned_to')
        task_type = request.POST.get('task_type', Tasks.TASK_TYPE_STORY)
        linked_story_id = request.POST.get('linked_story')
        project_id = request.POST.get('project')
        deadline = request.POST.get('deadline')
        
        # Find the employee by email, default to current user if not provided
        try:
            if new_assignee and is_manager: # Only manager can assign to others
                assigned_emp = emp.get(email_id=new_assignee)
            else:
                # Default to current user
                assigned_emp = current_user if current_user else emp.first()
        except app_users.DoesNotExist:
            assigned_emp = current_user if current_user else emp.first()  # fallback: assign to current user or first employee

        # Create the task with all fields
        task_data = {
            'title': new_title,
            'description': new_description,
            'status': new_status,
            'assigned_to': assigned_emp,
            'task_type': task_type,
        }
        
        if deadline:
            task_data['deadline'] = deadline
        
        # Add project if it's a story
        if task_type == Tasks.TASK_TYPE_STORY and project_id:
            try:
                project = Project.objects.get(id=project_id)
                # Verify that assigned_emp is a member of the project
                if not project.members.filter(id=assigned_emp.id).exists():
                    messages.error(request, "Assigned user must be a member of the selected project.")
                    return redirect('tasks:add_task')
                task_data['project'] = project
            except Project.DoesNotExist:
                pass
        
        # Handle story linking for defects and subtasks
        if linked_story_id:
            try:
                linked_story = Tasks.objects.get(id=linked_story_id, task_type=Tasks.TASK_TYPE_STORY)
                
                if task_type == Tasks.TASK_TYPE_DEFECT:
                    task_data['linked_story'] = linked_story
                elif task_type == Tasks.TASK_TYPE_SUBTASK:
                    task_data['parent_story'] = linked_story
            except Tasks.DoesNotExist:
                pass
        
        new_task = Tasks.objects.create(**task_data)
        
        # Log history
        if current_user:
            TaskHistory.objects.create(task=new_task, user=current_user, action="Task created")
        elif assigned_emp:
            TaskHistory.objects.create(task=new_task, user=assigned_emp, action="Task created")
            
        messages.success(request, f"{task_type.capitalize()} created successfully!")
        return redirect('tasks:home')
    
    if request.method == 'GET':
        # Get all projects for the dropdown
        projects = Project.objects.filter(is_archived=False).order_by('-created_at')
        
        # Exclude current user from employee list
        other_employees = app_users.objects.all()
        if current_user:
            other_employees = other_employees.exclude(email_id=current_user.email_id)
        
        context = {
            'status_choices': Tasks.STATUS_CHOICES,
            'employee': other_employees,
            'stories': stories,
            'task_types': Tasks.TASK_TYPE_CHOICES,
            'current_user': current_user,
            'projects': projects,
        }
        return render(request, 'add_task.html', context)

@require_POST
def update_status(request, pk):
    """Update an issue's status. Accepts a POST with 'status' in form data.

    Returns JSON: {'status':'success','new_status':...} or an error JSON.
    """
    new_status = request.POST.get('status')
    if not new_status:
        return JsonResponse({'error': 'Missing status'}, status=400)

    # Validate status value
    valid_statuses = dict(Tasks.STATUS_CHOICES).keys()
    if new_status not in valid_statuses:
        return JsonResponse({'error': 'Invalid status'}, status=400)

    issue = get_object_or_404(Tasks, pk=pk)
    old_status_display = issue.get_status_display()
    issue.status = new_status
    issue.save()
    
    # Log history
    if request.user.email:
        app_user = app_users.objects.filter(email_id=request.user.email).first()
        if app_user:
            TaskHistory.objects.create(task=issue, user=app_user, action=f"Status changed from {old_status_display} to {issue.get_status_display()}")

    return JsonResponse({'status': 'success', 'new_status': new_status, 'issue_id': pk})

def edit_task(request, pk):
    get_task = get_object_or_404(Tasks, pk=pk)
    emp = app_users.objects.all()
    
    # Check permissions
    is_manager = request.user.groups.filter(name="Manager").exists() or request.user.is_superuser
    current_user = None
    if request.user and request.user.email:
        current_user = app_users.objects.filter(email_id=request.user.email).first()

    if request.method == 'POST':
        new_title = request.POST.get('title')
        new_description = request.POST.get('description')
        new_status = request.POST.get('status')
        new_priority = request.POST.get('priority')
        new_assignee = request.POST.get('assigned_to')
        new_deadline = request.POST.get('deadline')
        
        # Capture old values for history
        old_title = get_task.title
        old_status = get_task.status
        old_priority = get_task.priority
        old_assignee = get_task.assigned_to
        old_deadline = get_task.deadline

        # Manager Privileges: Update everything
        if is_manager:
            if new_title: get_task.title = new_title
            if new_description: get_task.description = new_description
            if new_priority: get_task.priority = new_priority
            if new_deadline: get_task.deadline = new_deadline
            if new_assignee: get_task.assigned_to = emp.get(email_id=new_assignee)
        
        # User & Manager: Update Status
        if new_status:
            get_task.status = new_status

        get_task.save()
        
        # Log changes
        if current_user:
            if old_title != get_task.title:
                TaskHistory.objects.create(task=get_task, user=current_user, action="Title updated")
            if old_status != get_task.status:
                old_status_display = dict(Tasks.STATUS_CHOICES).get(old_status, old_status)
                TaskHistory.objects.create(task=get_task, user=current_user, action=f"Status changed from {old_status_display} to {get_task.get_status_display()}")
            if old_priority != get_task.priority:
                TaskHistory.objects.create(task=get_task, user=current_user, action=f"Priority changed to {get_task.get_priority_display()}")
            if old_assignee != get_task.assigned_to:
                TaskHistory.objects.create(task=get_task, user=current_user, action=f"Assigned to {get_task.assigned_to.first_name} {get_task.assigned_to.last_name}")
            if old_deadline != get_task.deadline:
                TaskHistory.objects.create(task=get_task, user=current_user, action="Deadline updated")

        return redirect('tasks:home')
    if request.method == 'GET':
        context = {
            'task': get_task,
            'status_choices': Tasks.STATUS_CHOICES,
            'employee': app_users.objects.all(),
            'is_manager': is_manager,
            'current_user': current_user,
        }
        return render(request, 'edit_task.html', context)


def user_crud(request):
    if not (request.user.groups.filter(name="Manager").exists() or request.user.is_superuser):
        messages.error(request, "Access denied. Manager privileges required.")
        return redirect('tasks:home')
    return render(request, 'manage_users.html')

def user_list(request):
    if not (request.user.groups.filter(name="Manager").exists() or request.user.is_superuser):
        messages.error(request, "Access denied. Manager privileges required.")
        return redirect('tasks:home')
    app_users_list = app_users.objects.all()
    context = {
        'app_users': app_users_list
    }
    return render(request, 'app_user_list.html', context)



def user_details(request, pk):
    app_user = get_object_or_404(app_users, pk=pk)
    user_projects = Project.objects.filter(members=app_user).order_by('-created_at')
    context = {
        'app_users': app_user,
        'user_projects': user_projects
    }
    return render(request, 'app_user_details.html', context)


def create_users(request):
    if not (request.user.groups.filter(name="Manager").exists() or request.user.is_superuser):
        messages.error(request, "Access denied. Manager privileges required.")
        return redirect('tasks:home')
    # Use the unified manage_user view in 'create' (admin) mode
    return manage_user(request, mode='create')


def manage_user(request, mode='register'):
    """Unified view to handle both user self-registration and admin-created users.

    mode: 'register' (public signup) or 'create' (admin creating user)
    """
    header_text = 'Register' if mode == 'register' else 'Create New User'
    button_text = 'Register' if mode == 'register' else 'Create'

    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email_id = request.POST.get('email')
        password = request.POST.get('password')
        password2 = request.POST.get('password2')

        # Validation
        if not all([first_name, last_name, email_id, password, password2]):
            messages.error(request, "All fields are required")
            return render(request, 'signup.html', {'header_text': header_text, 'button_text': button_text, 'mode': mode})

        if password != password2:
            messages.error(request, "Passwords do not match")
            return render(request, 'signup.html', {'header_text': header_text, 'button_text': button_text, 'mode': mode})

        if mode == 'register':
            # During registration we also create a Django auth User
            if User.objects.filter(email=email_id).exists():
                messages.error(request, "Email already exists")
                return render(request, 'signup.html', {'header_text': header_text, 'button_text': button_text, 'mode': mode})
        else:
            # For admin-created users, ensure app_users email is unique
            if app_users.objects.filter(email_id=email_id).exists():
                messages.error(request, "Email already exists")
                return render(request, 'signup.html', {'header_text': header_text, 'button_text': button_text, 'mode': mode})

        try:
            # Username is first+last (no space) lowercased to avoid issues
            username = (first_name + last_name).lower()
            # read phone and two_factor
            phone = request.POST.get('phone')
            two_factor_flag = True if request.POST.get('two_factor_enabled') else False

            User.objects.create_user(username=username, email=email_id, password=password, first_name=first_name, last_name=last_name)
            # create app_users record in both modes
            app_users.objects.create(first_name=first_name, last_name=last_name, email_id=email_id, password=password, phone_number=phone, two_factor_enabled=two_factor_flag)

            if mode == 'register':
                messages.success(request, "Account created successfully! You can log in now.")
                return redirect('tasks:login')
            else:
                messages.success(request, "User created successfully!")
                return redirect('tasks:app_user_list')
        except Exception as e:
            messages.error(request, f'{header_text} failed: {str(e)}')
            return render(request, 'signup.html', {'header_text': header_text, 'button_text': button_text, 'mode': mode})

    else:
        return render(request, 'signup.html', {'header_text': header_text, 'button_text': button_text, 'mode': mode})


@login_required(login_url='tasks:login')
def create_project(request):
    """Create a new Project and optionally redirect to project list."""
    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            proj = form.save(commit=False)
            proj.created_by = request.user
            proj.save()
            messages.success(request, f'Project "{proj.name}" created.')
            return redirect('tasks:project_list')
    else:
        form = ProjectForm()
    return render(request, 'project_create.html', {'form': form})


@login_required(login_url='tasks:login')
def update_project(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            messages.success(request, f'Project "{project.name}" updated.')
            return redirect('tasks:project_list')
    else:
        form = ProjectForm(instance=project)
    return render(request, 'project_update.html', {'form': form, 'project': project})


@login_required(login_url='tasks:login')
def assign_project(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        form = AssignProjectForm(request.POST)
        if form.is_valid():
            members = form.cleaned_data['members']
            project.members.set(members)
            project.save()
            messages.success(request, f'Updated members for project "{project.name}".')
            return redirect('tasks:project_detail', pk=pk)
    else:
        form = AssignProjectForm(initial={'members': project.members.all()})
    return render(request, 'project_assign.html', {'form': form, 'project': project})


@login_required(login_url='tasks:login')
def project_list(request):
    projects = Project.objects.filter(is_archived=False).order_by('-created_at')
    return render(request, 'project_list.html', {'projects': projects})


@login_required(login_url='tasks:login')
def delete_project(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        project.delete()
        messages.success(request, f'Project "{project.name}" deleted.')
        return redirect('tasks:project_list')
    return render(request, 'project_delete_confirm.html', {'project': project})


@login_required(login_url='tasks:login')
def project_detail(request, pk):
    project = get_object_or_404(Project, pk=pk)
    # include an AssignProjectForm so the detail page can render the assign-members modal
    assign_form = AssignProjectForm(initial={'members': project.members.all()})
    return render(request, 'project_detail.html', {'project': project, 'assign_form': assign_form})


@login_required(login_url='tasks:login')
def toggle_archive_project(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        project.is_archived = not project.is_archived
        project.save()
        if project.is_archived:
            messages.success(request, f'Project "{project.name}" archived.')
            return redirect('tasks:project_list')
        else:
            messages.success(request, f'Project "{project.name}" unarchived.')
            return redirect('tasks:archived_project_list')
    return render(request, 'project_archive_confirm.html', {'project': project})

@login_required(login_url='tasks:login')
def archived_project_list(request):
    projects = Project.objects.filter(is_archived=True).order_by('-created_at')
    return render(request, 'archived_project_list.html', {'projects': projects})


@login_required(login_url='tasks:login')
def archive_task(request, pk):
    """Archive or unarchive a task - only managers can perform this action"""
    task = get_object_or_404(Tasks, pk=pk)
    is_manager = request.user.groups.filter(name="Manager").exists()
    
    # Only managers can archive/unarchive tasks
    if not is_manager:
        messages.error(request, 'Only managers can archive or unarchive tasks.')
        return redirect('tasks:all_tasks')
    
    if request.method == 'POST':
        # Toggle the archived status
        task.is_archived = not task.is_archived
        
        if task.is_archived:
            # If archiving, get the reason
            archive_reason = request.POST.get('archive_reason', '').strip()
            if not archive_reason:
                messages.error(request, 'Please provide a reason for archiving.')
                # Reverse the toggle if reason is missing
                task.is_archived = False
                return redirect('tasks:edit_task', pk=pk)
            task.archive_reason = archive_reason
            messages.success(request, f'Task "{task.title}" has been archived.')
        else:
            # If unarchiving, clear the reason
            task.archive_reason = None
            messages.success(request, f'Task "{task.title}" has been unarchived.')
        
        task.save()
        
        if task.is_archived:
            return redirect('tasks:archived_task_list')
        else:
            return redirect('tasks:all_tasks')
    
    # For GET request, show confirmation page
    context = {'task': task, 'is_manager': is_manager}
    return render(request, 'task_archive_confirm.html', context)


@login_required(login_url='tasks:login')
def archived_task_list(request):
    """View archived tasks - only accessible to managers"""
    is_manager = request.user.groups.filter(name="Manager").exists()
    
    if not is_manager:
        messages.error(request, 'Only managers can view archived tasks.')
        return redirect('tasks:all_tasks')
    
    archived_tasks = Tasks.objects.filter(is_archived=True).order_by('-created_at')
    
    # Sort by priority
    priority_order = {'critical': 0, 'urgent': 1, 'high': 2, 'medium': 3, 'low': 4}
    archived_tasks = sorted(archived_tasks, key=lambda x: priority_order.get(x.priority, 5))
    
    return render(request, 'archived_task_list.html', {'tasks': archived_tasks})


def send_otp_to_phone(phone_number, code):
    """Send OTP to phone. Placeholder implementation.

    In production replace this with an SMS provider (Twilio, Nexmo, etc.).
    This function will currently just log the code and return True.
    """
    if not phone_number:
        raise ValueError('No phone number provided')
    # Placeholder: in real life use Twilio or another SMS API. Example env-based flow:
    # if os.getenv('TWILIO_ACCOUNT_SID'):
    #     send via Twilio
    logging.info(f"Sending OTP {code} to {phone_number}")
    # For development convenience also print to console
    print(f"[DEV SMS] OTP for {phone_number}: {code}")
    return True


def verify_otp(request):
    """Verify OTP that was sent to the user's phone. On success log the user in."""
    pending_id = request.session.get('pending_2fa_user_id')
    if not pending_id:
        messages.error(request, 'No pending 2FA session. Please login again.')
        return redirect('tasks:login')

    user = get_object_or_404(User, pk=pending_id)
    app_user = app_users.objects.filter(email_id=user.email).first()

    if request.method == 'POST':
        otp = request.POST.get('otp')
        if not otp:
            messages.error(request, 'Enter the OTP sent to your phone.')
            return render(request, 'verify_otp.html', {'phone': app_user.phone_number if app_user else None})

        # check expiry (5 minutes)
        if not app_user or not app_user.otp_code:
            messages.error(request, 'No OTP found. Please login again.')
            return redirect('tasks:login')

        age = timezone.now() - (app_user.otp_created_at or timezone.now())
        if age > timedelta(minutes=5):
            messages.error(request, 'OTP expired. Please login again to request a new code.')
            return redirect('tasks:login')

        if otp == app_user.otp_code:
            # success: clear OTP and log user in
            app_user.otp_code = None
            app_user.otp_created_at = None
            app_user.save()
            # finalize login
            login(request, user)
            # clear pending session key
            try:
                del request.session['pending_2fa_user_id']
            except KeyError:
                pass
            messages.success(request, 'Logged in successfully')
            return redirect('tasks:home')
        else:
            messages.error(request, 'Invalid OTP')
            return render(request, 'verify_otp.html', {'phone': app_user.phone_number if app_user else None})

    return render(request, 'verify_otp.html', {'phone': app_user.phone_number if app_user else None})


@login_required(login_url='tasks:login')
def add_subtask(request, parent_id):
    """Create a subtask for a story"""
    parent_story = get_object_or_404(Tasks, pk=parent_id, task_type=Tasks.TASK_TYPE_STORY)
    emp = app_users.objects.all()
    
    # Get current user's app_users record
    current_user = None
    if request.user and request.user.email:
        current_user = app_users.objects.filter(email_id=request.user.email).first()
    
    # If parent story has a project, restrict employees to project members
    project_members = emp
    if parent_story.project:
        project_members = parent_story.project.members.all()
        # Check if current user is a project member
        if current_user and not project_members.filter(id=current_user.id).exists():
            messages.error(request, "You are not a member of the project this story belongs to.")
            return redirect('tasks:edit_task', pk=parent_id)
    
    if request.method == 'POST':
        new_title = request.POST.get('title')
        new_description = request.POST.get('description')
        new_status = request.POST.get('status')
        new_assignee = request.POST.get('assigned_to')
        deadline = request.POST.get('deadline')
        
        try:
            if new_assignee:
                assigned_emp = project_members.get(email_id=new_assignee)
            else:
                # Default to current user
                assigned_emp = current_user if current_user else project_members.first()
        except app_users.DoesNotExist:
            assigned_emp = current_user if current_user else project_members.first()
        
        # Verify assigned employee is a project member if project exists
        if parent_story.project and assigned_emp:
            if not parent_story.project.members.filter(id=assigned_emp.id).exists():
                messages.error(request, "Assigned user must be a member of the project.")
                return redirect('tasks:add_subtask', parent_id=parent_id)
        
        task_data = {
            'title': new_title,
            'description': new_description,
            'status': new_status,
            'assigned_to': assigned_emp,
            'task_type': Tasks.TASK_TYPE_SUBTASK,
            'parent_story': parent_story
        }
        if deadline:
            task_data['deadline'] = deadline
            
        new_subtask = Tasks.objects.create(**task_data)
        
        if current_user:
            TaskHistory.objects.create(task=new_subtask, user=current_user, action="Subtask created")
            
        messages.success(request, f"Subtask created and linked to story '{parent_story.title}'")
        return redirect('tasks:edit_task', pk=parent_id)
    
    context = {
        'parent_story': parent_story,
        'employee': project_members.exclude(email_id=current_user.email_id) if current_user else project_members,
        'status_choices': Tasks.STATUS_CHOICES,
        'current_user': current_user,
    }
    return render(request, 'add_subtask.html', context)


@login_required(login_url='tasks:login')
def add_comment(request, task_id):
    """Add a comment to a task"""
    from .models import TaskComment
    task = get_object_or_404(Tasks, pk=task_id)
    
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        if content:
            current_user = app_users.objects.filter(email_id=request.user.email).first()
            if current_user:
                TaskComment.objects.create(
                    task=task,
                    commented_by=current_user,
                    content=content
                )
                messages.success(request, "Comment added successfully!")
        return redirect('tasks:edit_task', pk=task_id)
    
    return redirect('tasks:edit_task', pk=task_id)


@login_required(login_url='tasks:login')
def edit_comment(request, comment_id):
    """Edit a comment"""
    from .models import TaskComment
    comment = get_object_or_404(TaskComment, pk=comment_id)
    current_user = app_users.objects.filter(email_id=request.user.email).first()
    
    # Only allow editing own comments
    if current_user != comment.commented_by:
        messages.error(request, "You can only edit your own comments!")
        return redirect('tasks:edit_task', pk=comment.task.id)
    
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        if content:
            comment.content = content
            comment.save()
            messages.success(request, "Comment updated successfully!")
        return redirect('tasks:edit_task', pk=comment.task.id)
    
    return redirect('tasks:edit_task', pk=comment.task.id)


@login_required(login_url='tasks:login')
def delete_comment(request, comment_id):
    """Delete a comment"""
    from .models import TaskComment
    comment = get_object_or_404(TaskComment, pk=comment_id)
    task_id = comment.task.id
    current_user = app_users.objects.filter(email_id=request.user.email).first()
    
    # Only allow deleting own comments
    if current_user != comment.commented_by:
        messages.error(request, "You can only delete your own comments!")
        return redirect('tasks:edit_task', pk=task_id)
    
    comment.delete()
    messages.success(request, "Comment deleted successfully!")
    return redirect('tasks:edit_task', pk=task_id)


@login_required(login_url='tasks:login')
def get_project_members(request):
    """AJAX endpoint to fetch project members for dynamic dropdown"""
    project_id = request.GET.get('project_id')
    
    if not project_id:
        return JsonResponse({'status': 'error', 'message': 'Project ID is required'}, status=400)
    
    try:
        project = Project.objects.get(id=project_id)
    except Project.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': 'Project not found'}, status=404)
    
    # Get project members
    members = project.members.all().values('email_id', 'first_name', 'last_name')
    
    # Format members for dropdown
    members_list = [
        {
            'email_id': member['email_id'],
            'display_name': f"{member['first_name']} {member['last_name']}"
        }
        for member in members
    ]
    
    return JsonResponse({
        'status': 'success',
        'members': members_list,
        'project_name': project.name
    })
