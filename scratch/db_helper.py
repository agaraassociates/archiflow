import os
import sys

agara_dir = os.path.abspath('agara_cursor_setup/Agara')
sys.path.insert(0, agara_dir)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from apps.projects.models import Project
from apps.clients.models import Client
from rest_framework.authtoken.models import Token
from django.contrib.auth import get_user_model
User = get_user_model()

action = sys.argv[1] if len(sys.argv) > 1 else 'check'

if action == 'create':
    c = Client.objects.first()
    p = Project.objects.create(
        name='E2E Live Completion Test',
        client=c,
        type='residential',
        status='in_progress',
        progress_percent=50
    )
    print(p.id)
elif action == 'create_cofounder':
    User.objects.filter(email='test_cofounder_verify@agara.local').delete()
    u = User.objects.create(
        email='test_cofounder_verify@agara.local',
        role='co_founder',
        is_staff=True,
        is_active=True,
        restrictions={'can_permanently_delete_records': False}
    )
    t, _ = Token.objects.get_or_create(user=u)
    print(t.key)
elif action == 'create_client':
    User.objects.filter(email='test_client_verify@agara.local').delete()
    c = Client.objects.get(id=10)
    u = User.objects.create(
        email='test_client_verify@agara.local',
        role='client',
        client=c,
        is_staff=False,
        is_active=True
    )
    t, _ = Token.objects.get_or_create(user=u)
    print(t.key)
elif action == 'cleanup_users':
    User.objects.filter(email__in=['test_cofounder_verify@agara.local', 'test_client_verify@agara.local']).delete()
    print("Users cleaned up")
elif action == 'check':
    print(f"Total={Project.all_objects.count()}, Completed={Project.objects.filter(status='completed', is_deleted=False).count()}, Active={Project.objects.filter(is_deleted=False).exclude(status='completed').count()}, SoftDeleted={Project.all_objects.filter(is_deleted=True).count()}, Users={User.objects.count()}")
elif action == 'delete':
    if len(sys.argv) > 2:
        pid = int(sys.argv[2])
        Project.all_objects.filter(id=pid).delete()
        print(f"Deleted project {pid}")
