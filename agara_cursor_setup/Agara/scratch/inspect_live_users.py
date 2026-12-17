import os
import sys
import json
import django

sys.path.insert(0, r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from apps.accounts.models import User, UserRole

users = User.objects.all().order_by("id")
print(f"Total users in live database: {users.count()}")

role_counts = {}
for role_choice, _ in UserRole.choices:
    role_counts[role_choice] = User.objects.filter(role=role_choice).count()

print("\n=== USER COUNT BY ROLE ===")
for r, count in role_counts.items():
    print(f"  {r:<12}: {count}")

print("\n=== DETAILED USER ACCOUNTS ===")
for u in users:
    print(f"ID: {u.id:<3} | Email: {u.email:<30} | Role: {u.role:<10} | Active: {str(u.is_active):<5} | Staff: {str(u.is_staff):<5} | Super: {str(u.is_superuser):<5}")
    if u.restrictions:
        print(f"   Restrictions: {json.dumps(u.restrictions)}")
    else:
        print(f"   Restrictions: <empty / none>")
