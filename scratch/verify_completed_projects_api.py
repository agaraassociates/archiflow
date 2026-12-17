import os
import sys

# Setup Django environment
agara_dir = os.path.abspath('agara_cursor_setup/Agara')
sys.path.insert(0, agara_dir)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from apps.projects.models import Project
from apps.clients.models import Client

User = get_user_model()

def run_tests():
    print("=== ArchiFlow Completed Projects API Verification ===")
    
    # 1. Baseline verification
    initial_total_projects = Project.all_objects.count()
    initial_completed = Project.objects.filter(status='completed', is_deleted=False).count()
    initial_active = Project.objects.filter(is_deleted=False).exclude(status='completed').count()
    initial_deleted = Project.all_objects.filter(is_deleted=True).count()
    initial_users = User.objects.count()
    
    print(f"Initial State: Total={initial_total_projects}, Completed={initial_completed}, Active={initial_active}, SoftDeleted={initial_deleted}, Users={initial_users}")
    assert initial_total_projects == 13, f"Expected 13 projects, found {initial_total_projects}"
    assert initial_completed == 3, f"Expected 3 completed projects, found {initial_completed}"
    assert initial_active == 8, f"Expected 8 active projects, found {initial_active}"
    assert initial_deleted == 2, f"Expected 2 deleted projects, found {initial_deleted}"
    assert initial_users == 5, f"Expected 5 users, found {initial_users}"

    # Setup clients for roles
    founder_user = User.objects.filter(email='agaraassociates@gmail.com').first() or User.objects.filter(is_superuser=True).first()
    founder_token, _ = Token.objects.get_or_create(user=founder_user)
    
    admin_user = User.objects.filter(email='admin@agara.local').first()
    admin_token, _ = Token.objects.get_or_create(user=admin_user)
    
    founder_client = APIClient()
    founder_client.credentials(HTTP_AUTHORIZATION='Token ' + founder_token.key)
    
    admin_client = APIClient()
    admin_client.credentials(HTTP_AUTHORIZATION='Token ' + admin_token.key)

    # 2. Test Founder: GET /api/projects/completed/
    res = founder_client.get('/api/projects/completed/')
    print(f"Founder GET /api/projects/completed/: status={res.status_code}")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    data = res.json()
    completed_items = data.get('results', data.get('data', []))
    print(f"Founder received {len(completed_items)} completed projects (count={data.get('count')})")
    assert len(completed_items) == 3, f"Expected 3 completed projects, got {len(completed_items)}"
    for item in completed_items:
        assert item['status'] == 'completed', f"Project {item['id']} status is not completed"
        print(f"  - Completed Project #{item['id']}: {item['name']} (updated_at: {item.get('updated_at')})")

    # 3. Test Admin: GET /api/projects/completed/
    res = admin_client.get('/api/projects/completed/')
    print(f"Admin GET /api/projects/completed/: status={res.status_code}")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"

    # 4. Test Co-Founder without permanent delete permission
    # Temporarily create test user for cofounder check, verify 403, and delete test user
    cofounder = User.objects.create(
        email='test_cofounder_verify@agara.local',
        role='co_founder',
        is_staff=True,
        is_active=True,
        restrictions={'can_permanently_delete_records': False}
    )
    cofounder_token = Token.objects.create(user=cofounder)
    cofounder_client = APIClient()
    cofounder_client.credentials(HTTP_AUTHORIZATION='Token ' + cofounder_token.key)
    
    # Co-founder can list completed projects
    res = cofounder_client.get('/api/projects/completed/')
    print(f"Co-Founder GET /api/projects/completed/: status={res.status_code}")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    
    # Co-founder CANNOT permanently delete
    res = cofounder_client.delete('/api/projects/14/permanent/')
    print(f"Co-Founder DELETE /api/projects/14/permanent/: status={res.status_code}")
    assert res.status_code == 403, f"Expected 403 Forbidden for restricted co-founder, got {res.status_code}"
    
    # 5. Test Client user
    client_user = User.objects.create(
        email='test_client_verify@agara.local',
        role='client',
        is_staff=False,
        is_active=True
    )
    client_token = Token.objects.create(user=client_user)
    client_client = APIClient()
    client_client.credentials(HTTP_AUTHORIZATION='Token ' + client_token.key)
    
    # Client CANNOT list completed projects (IsAdminUser permission)
    res = client_client.get('/api/projects/completed/')
    print(f"Client GET /api/projects/completed/: status={res.status_code}")
    assert res.status_code == 403, f"Expected 403 Forbidden for client, got {res.status_code}"

    # Client CANNOT patch project status
    res = client_client.patch('/api/projects/11/', {'status': 'completed'}, format='json')
    print(f"Client PATCH /api/projects/11/: status={res.status_code}")
    assert res.status_code == 403, f"Expected 403 Forbidden for client patch, got {res.status_code}"

    # Clean up test users
    cofounder.delete()
    client_user.delete()
    print("Cleaned up temporary test users.")

    # 6. Test Temporary Project Mutation & Permanent Delete Integrity (Full cycle)
    default_client = Client.objects.first()
    temp_proj = Project.objects.create(
        client=default_client,
        name="Temporary Verification Project",
        type="residential",
        status="in_progress",
        progress_percent=50
    )
    temp_id = temp_proj.id
    print(f"Created temporary project #{temp_id} with status='in_progress'")

    # Mark as completed via PATCH
    res = founder_client.patch(f'/api/projects/{temp_id}/', {'status': 'completed'}, format='json')
    print(f"Founder PATCH /api/projects/{temp_id}/ status='completed': status={res.status_code}")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    data = res.json()
    res_status = data.get('data', {}).get('status') if isinstance(data.get('data'), dict) else data.get('status')
    assert res_status == 'completed', f"Status was not updated to completed, got {res_status}"

    # Verify it now appears in completed list
    res = founder_client.get('/api/projects/completed/')
    completed_ids = [p['id'] for p in res.json().get('results', res.json().get('data', []))]
    assert temp_id in completed_ids, f"Project {temp_id} not in completed list"
    print(f"Verified project #{temp_id} appears in /api/projects/completed/")

    # Permanently delete it
    res = founder_client.delete(f'/api/projects/{temp_id}/permanent/')
    print(f"Founder DELETE /api/projects/{temp_id}/permanent/: status={res.status_code}")
    assert res.status_code in [200, 204], f"Expected 200/204, got {res.status_code}"
    assert not Project.all_objects.filter(id=temp_id).exists(), "Project was not permanently deleted"
    print(f"Verified project #{temp_id} is permanently removed.")

    # 7. Final baseline check
    final_total_projects = Project.all_objects.count()
    final_completed = Project.objects.filter(status='completed', is_deleted=False).count()
    final_active = Project.objects.filter(is_deleted=False).exclude(status='completed').count()
    final_deleted = Project.all_objects.filter(is_deleted=True).count()
    final_users = User.objects.count()

    print(f"Final State: Total={final_total_projects}, Completed={final_completed}, Active={final_active}, SoftDeleted={final_deleted}, Users={final_users}")
    assert final_total_projects == initial_total_projects, "Project count altered!"
    assert final_completed == initial_completed, "Completed project count altered!"
    assert final_active == initial_active, "Active project count altered!"
    assert final_deleted == initial_deleted, "Deleted project count altered!"
    assert final_users == initial_users, "User count altered!"
    print("ALL API VERIFICATIONS PASSED WITH 100% BASELINE INTEGRITY!")

if __name__ == '__main__':
    run_tests()
