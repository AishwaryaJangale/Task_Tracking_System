from django.apps import AppConfig


class TasksConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'tasks'
    
    def ready(self):
        """Run migrations when app is ready"""
        from django.core.management import call_command
        from django.db import connection
        
        # Check if we need to run migrations
        try:
            # Try to access the archive_reason column
            with connection.cursor() as cursor:
                cursor.execute("SELECT archive_reason FROM tasks_tasks LIMIT 1")
        except Exception:
            # Column doesn't exist, run migrations
            try:
                call_command('migrate', 'tasks', verbosity=0)
            except Exception as e:
                print(f"Migration error (non-critical): {e}")

