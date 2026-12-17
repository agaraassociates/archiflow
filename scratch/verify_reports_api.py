import os
import sys

# Setup Django environment
script_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(script_dir)
agara_dir = os.path.join(root_dir, 'agara_cursor_setup', 'Agara')
sys.path.insert(0, agara_dir)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from apps.projects.models import Project
from apps.clients.models import Client
from apps.documents.models import Document
from apps.audit.models import AuditLog

User = get_user_model()

def run_tests():
    print("=== ArchiFlow Reports API & RBAC Verification ===")
    
    # 1. Baseline counts
    total_projects = Project.all_objects.count()
    completed_projects = Project.objects.filter(status='completed', is_deleted=False).count()
    active_projects = Project.objects.filter(is_deleted=False).exclude(status='completed').count()
    total_users = User.objects.count()
    total_docs = Document.objects.count()
    total_audit_logs = AuditLog.objects.count()
    
    print(f"Baseline: Projects={total_projects} (Active={active_projects}, Completed={completed_projects}), Users={total_users}, Documents={total_docs}, AuditLogs={total_audit_logs}")
    
    # Setup API clients using existing baseline users & in-memory role objects
    founder_user = User.objects.filter(is_superuser=True).first()
    admin_user = User.objects.filter(role='admin').first()
    cofounder_user = User(id=9991, email='cofounder.test@agara.local', role='co_founder', is_staff=True, is_superuser=False)
    client_user = User(id=9992, email='client.test@agara.local', role='client', is_staff=False, is_superuser=False)
    
    print(f"Users: Founder={founder_user.email} (staff={founder_user.is_staff}), Admin={admin_user.email} (staff={admin_user.is_staff}), CoFounder={cofounder_user.email} (staff={cofounder_user.is_staff}), Client={client_user.email} (staff={client_user.is_staff})")
    
    founder_client = APIClient()
    founder_client.force_authenticate(user=founder_user)
    
    admin_client = APIClient()
    admin_client.force_authenticate(user=admin_user)
    
    cofounder_client = APIClient()
    cofounder_client.force_authenticate(user=cofounder_user)
    
    client_api = APIClient()
    client_api.force_authenticate(user=client_user)
    
    # 2. Test GET /api/reports/types/
    res = founder_client.get('/api/reports/types/')
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    types_data = res.json()
    report_types = types_data.get('report_types', types_data.get('types', []))
    print(f"GET /api/reports/types/ returned {len(report_types)} types:")
    for t in report_types:
        print(f"  - {t['type']}: {t['label']}")
    
    type_slugs = {t['type'] for t in report_types}
    assert 'project-summary' in type_slugs
    assert 'boq-summary' in type_slugs
    assert 'financial-summary' in type_slugs
    assert 'client-portfolio' in type_slugs
    print("PASS: All 4 canonical report types confirmed.")
    
    # 3. Test Staff access to all 4 reports
    for name, c in [('Founder', founder_client), ('Admin', admin_client), ('Co-Founder', cofounder_client)]:
        for endpoint, key in [
            ('/api/reports/project-summary/', 'report'),
            ('/api/reports/financial-summary/', 'report'),
            ('/api/reports/boq-summary/', 'data'),
            ('/api/reports/client-portfolio/', 'report'),
        ]:
            r = c.get(endpoint)
            assert r.status_code == 200, f"{name} {endpoint} expected 200, got {r.status_code}"
            payload = r.json()
            assert payload.get('success') is True, f"{name} {endpoint} success flag not True"
            assert key in payload or 'report' in payload or 'data' in payload, f"{name} {endpoint} missing expected payload key"
        print(f"PASS: {name} can access all report endpoints.")
        
    # 4. Test Client RBAC denial (403 Forbidden on all endpoints)
    for endpoint in [
        '/api/reports/',
        '/api/reports/types/',
        '/api/reports/project-summary/',
        '/api/reports/financial-summary/',
        '/api/reports/boq-summary/',
        '/api/reports/client-portfolio/',
    ]:
        r = client_api.get(endpoint)
        assert r.status_code == 403, f"Client {endpoint} expected 403, got {r.status_code}"
    print("PASS: Client is strictly denied (403 Forbidden) on all report endpoints.")
    
    # 5. Verify database integrity post-read
    assert Project.all_objects.count() == total_projects
    assert Document.objects.count() == total_docs
    assert AuditLog.objects.count() == total_audit_logs
    print(f"PASS: Database integrity preserved. No documents or audit logs created during read operations.")
    print("\nALL BACKEND API & RBAC CHECKS PASSED SUCCESSFULLY.")

if __name__ == '__main__':
    run_tests()
