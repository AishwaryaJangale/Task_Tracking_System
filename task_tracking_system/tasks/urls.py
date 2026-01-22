from django.urls import path, include
from .views import create_users, signup_view, login_view,home, logout_view, my_tasks,all_tasks, add_task, update_status, edit_task, user_list, user_details,user_crud, verify_otp, create_project, update_project, assign_project, project_list, delete_project, project_detail, archived_project_list, toggle_archive_project, add_subtask, add_comment, edit_comment, delete_comment, task_detail_panel, get_project_members, archive_task, archived_task_list

urlpatterns = [
    path('accounts/', include('django.contrib.auth.urls')),
    path('signup/', signup_view, name='signup'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('my-tasks/', my_tasks, name='my_tasks'),
    path('all-tasks/', all_tasks, name='all_tasks'),
    path('add_task/', add_task, name='add_task'),
    path('add_subtask/<int:parent_id>/', add_subtask, name='add_subtask'),
    path('update_status/<int:pk>/', update_status, name='update_status'),
    path('edit_task/<int:pk>/', edit_task, name='edit_task'),
    path('', home, name='home'),
    path('users/',user_list ,name='app_user_list'),
    path('users/<int:pk>/', user_details, name='user_details'),
    path('users/create/', create_users, name='create_user'),
    path('verify-otp/', verify_otp, name='verify_otp'),
    path('users/manage_user/', user_crud, name='manage_user')
    ,
    # Project management routes (minimal placeholders)
    path('projects/create/', create_project, name='create_project'),
    path('projects/<int:pk>/', project_detail, name='project_detail'),
    path('projects/<int:pk>/update/', update_project, name='update_project'),
    path('projects/<int:pk>/delete/', delete_project, name='delete_project'),
    path('projects/<int:pk>/assign/', assign_project, name='assign_project'),
    path('projects/', project_list, name='project_list'),
    path('projects/archived/', archived_project_list, name='archived_project_list'),
    path('projects/<int:pk>/archive/', toggle_archive_project, name='archive_project'),
    path('tasks/<int:pk>/archive/', archive_task, name='archive_task'),
    path('tasks/archived/', archived_task_list, name='archived_task_list'),
    path('comments/<int:task_id>/add/', add_comment, name='add_comment'),
    path('comments/<int:comment_id>/edit/', edit_comment, name='edit_comment'),
    path('comments/<int:comment_id>/delete/', delete_comment, name='delete_comment'),
    path('task/<int:task_id>/detail/', task_detail_panel, name='task_detail_panel'),
    path('api/project-members/', get_project_members, name='get_project_members'),
]
