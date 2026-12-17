"""
Verification script for ArchiFlow Team User Management API and RBAC Invariants.
Tests all permissions, creation, editing, restrictions, activation, deactivation,
token revocation, and sole-founder protection.
"""
import os
import sys
import django

# Setup Django environment
sys.path.insert(0, os.path.abspath('agara_cursor_setup/Agara'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.authtoken.models import Token
from apps.accounts.models import User, UserRole
from apps.accounts.views import (
    UserListCreateView,
    UserDetailView,
    UserActivateView,
    UserDeactivateView,
)

factory = APIRequestFactory()

def run_tests():
    print("=" * 70)
    print("ARCHIFLOW TEAM USER MANAGEMENT — API & RBAC INVARIANT VERIFICATION")
    print("=" * 70)

    # Baseline accounts
    founder = User.objects.get(pk=4)
    admin = User.objects.get(pk=1)

    # Temporary test accounts
    temp_accounts = []

    try:
        # Create temp Co-Founder (with can_manage_users = True)
        cofounder_allowed, _ = User.objects.get_or_create(
            email="temp_cofounder_allowed@archiflow.test",
            defaults={
                "role": UserRole.CO_FOUNDER,
                "is_staff": True,
                "is_active": True,
                "restrictions": {"can_manage_users": True, "can_delete_projects": True},
            }
        )
        temp_accounts.append(cofounder_allowed)

        # Create temp Co-Founder (without can_manage_users)
        cofounder_restricted, _ = User.objects.get_or_create(
            email="temp_cofounder_restricted@archiflow.test",
            defaults={
                "role": UserRole.CO_FOUNDER,
                "is_staff": True,
                "is_active": True,
                "restrictions": {"can_manage_users": False},
            }
        )
        temp_accounts.append(cofounder_restricted)

        # Create temp Client user
        client_user, _ = User.objects.get_or_create(
            email="temp_client@archiflow.test",
            defaults={
                "role": UserRole.CLIENT,
                "is_staff": False,
                "is_active": True,
            }
        )
        temp_accounts.append(client_user)

        # -------------------------------------------------------------
        # TEST 1: Founder can list all permitted users
        # -------------------------------------------------------------
        req = factory.get("/api/users/")
        force_authenticate(req, user=founder)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        emails = [u["email"] for u in res.data["data"]]
        assert founder.email in emails, "Founder must see their own account"
        assert admin.email in emails, "Founder must see Admin account"
        assert cofounder_allowed.email in emails, "Founder must see Co-Founder account"
        print(f"[PASS] TEST 1: Founder can list all accounts ({len(emails)} returned)")

        # -------------------------------------------------------------
        # TEST 2: Admin cannot view Founder or Co-Founder in listing
        # -------------------------------------------------------------
        req = factory.get("/api/users/")
        force_authenticate(req, user=admin)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 200
        admin_emails = [u["email"] for u in res.data["data"]]
        assert founder.email not in admin_emails, "Admin must NOT see Founder account"
        assert cofounder_allowed.email not in admin_emails, "Admin must NOT see Co-Founder account"
        assert admin.email in admin_emails, "Admin sees other admins"
        print(f"[PASS] TEST 2: Admin sees only operational users (Founder and Co-Founder excluded)")

        # -------------------------------------------------------------
        # TEST 3: Admin cannot view Founder detail (403 Forbidden)
        # -------------------------------------------------------------
        req = factory.get(f"/api/users/{founder.id}/")
        force_authenticate(req, user=admin)
        res = UserDetailView.as_view()(req, pk=founder.id)
        assert res.status_code == 403, f"Expected 403, got {res.status_code}"
        print(f"[PASS] TEST 3: Admin cannot view Founder detail (HTTP 403 Forbidden)")

        # -------------------------------------------------------------
        # TEST 4: Co-Founder without can_manage_users receives 403
        # -------------------------------------------------------------
        req = factory.get("/api/users/")
        force_authenticate(req, user=cofounder_restricted)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 403, f"Expected 403, got {res.status_code}"
        print(f"[PASS] TEST 4: Co-Founder without can_manage_users blocked with HTTP 403")

        # -------------------------------------------------------------
        # TEST 5: Permitted Co-Founder can manage allowed operational users
        # -------------------------------------------------------------
        req = factory.get("/api/users/")
        force_authenticate(req, user=cofounder_allowed)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 200
        co_emails = [u["email"] for u in res.data["data"]]
        assert founder.email not in co_emails, "Co-Founder must NOT see Founder"
        assert admin.email in co_emails, "Co-Founder sees Admin"
        print(f"[PASS] TEST 5: Permitted Co-Founder can list operational accounts")

        # -------------------------------------------------------------
        # TEST 6: Client cannot access user management (403 Forbidden)
        # -------------------------------------------------------------
        req = factory.get("/api/users/")
        force_authenticate(req, user=client_user)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 403, f"Expected 403, got {res.status_code}"
        print(f"[PASS] TEST 6: Client strictly rejected with HTTP 403")

        # -------------------------------------------------------------
        # TEST 7: Founder can create an Admin account
        # -------------------------------------------------------------
        new_admin_email = "temp_created_admin@archiflow.test"
        req = factory.post("/api/users/", {
            "email": new_admin_email,
            "password": "SecurePassword123!",
            "firstName": "New",
            "lastName": "Admin",
            "role": "admin",
        }, format="json")
        force_authenticate(req, user=founder)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 201, f"Expected 201, got {res.status_code}: {res.data}"
        created_admin = User.objects.get(email=new_admin_email)
        temp_accounts.append(created_admin)
        assert created_admin.role == UserRole.ADMIN
        assert created_admin.first_name == "New"
        print(f"[PASS] TEST 7: Founder successfully created Admin account (ID {created_admin.id})")

        # -------------------------------------------------------------
        # TEST 8: Founder creates Co-Founder with restrictions
        # -------------------------------------------------------------
        new_co_email = "temp_created_cofounder@archiflow.test"
        req = factory.post("/api/users/", {
            "email": new_co_email,
            "password": "SecurePassword123!",
            "firstName": "Co",
            "lastName": "Founder",
            "role": "co_founder",
            "restrictions": {
                "can_manage_users": True,
                "can_manage_finance": True,
                "can_delete_finance": False,
            }
        }, format="json")
        force_authenticate(req, user=founder)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 201, f"Expected 201, got {res.status_code}: {res.data}"
        created_co = User.objects.get(email=new_co_email)
        temp_accounts.append(created_co)
        assert created_co.role == UserRole.CO_FOUNDER
        assert created_co.restrictions.get("can_manage_users") is True
        assert created_co.restrictions.get("can_manage_finance") is True
        print(f"[PASS] TEST 8: Founder successfully created Co-Founder with verified restrictions")

        # -------------------------------------------------------------
        # TEST 9: Admin cannot create a Co-Founder account (403 Forbidden)
        # -------------------------------------------------------------
        req = factory.post("/api/users/", {
            "email": "temp_admin_illegal@archiflow.test",
            "password": "SecurePassword123!",
            "role": "co_founder",
        }, format="json")
        force_authenticate(req, user=admin)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 400 or res.status_code == 403, f"Expected 400/403, got {res.status_code}"
        print(f"[PASS] TEST 9: Admin blocked from creating Co-Founder account ({res.status_code})")

        # -------------------------------------------------------------
        # TEST 10: Non-Founder cannot configure restrictions (Rejected)
        # -------------------------------------------------------------
        req = factory.post("/api/users/", {
            "email": "temp_illegal_restrictions@archiflow.test",
            "password": "SecurePassword123!",
            "role": "admin",
            "restrictions": {"can_manage_users": True},
        }, format="json")
        force_authenticate(req, user=admin)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 400, f"Expected 400, got {res.status_code}: {res.data}"
        print(f"[PASS] TEST 10: Non-Founder setting restrictions blocked with 400 Bad Request")

        # -------------------------------------------------------------
        # TEST 11: Founder updates Co-Founder restrictions & verifies persistence
        # -------------------------------------------------------------
        req = factory.patch(f"/api/users/{created_co.id}/", {
            "restrictions": {
                "can_manage_users": False,
                "can_delete_projects": True,
                "can_edit_settings": True,
            }
        }, format="json")
        force_authenticate(req, user=founder)
        res = UserDetailView.as_view()(req, pk=created_co.id)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        created_co.refresh_from_db()
        assert created_co.restrictions.get("can_manage_users") is False
        assert created_co.restrictions.get("can_edit_settings") is True
        print(f"[PASS] TEST 11: Founder updated Co-Founder restrictions and verified persistence")

        # -------------------------------------------------------------
        # TEST 12: Admin cannot modify Founder account (403 Forbidden)
        # -------------------------------------------------------------
        req = factory.patch(f"/api/users/{founder.id}/", {
            "firstName": "Hacked",
        }, format="json")
        force_authenticate(req, user=admin)
        res = UserDetailView.as_view()(req, pk=founder.id)
        assert res.status_code == 403, f"Expected 403, got {res.status_code}"
        founder.refresh_from_db()
        assert founder.first_name != "Hacked"
        print(f"[PASS] TEST 12: Admin cannot modify Founder account (HTTP 403 Forbidden)")

        # -------------------------------------------------------------
        # TEST 13: Deactivation updates status & revokes active DRF token
        # -------------------------------------------------------------
        # Issue an active token to created_admin
        token, _ = Token.objects.get_or_create(user=created_admin)
        assert Token.objects.filter(user=created_admin).exists(), "Token must exist"

        req = factory.post(f"/api/users/{created_admin.id}/deactivate/")
        force_authenticate(req, user=founder)
        res = UserDeactivateView.as_view()(req, pk=created_admin.id)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        created_admin.refresh_from_db()
        assert created_admin.is_active is False, "User must be deactivated"
        assert not Token.objects.filter(user=created_admin).exists(), "Token must be automatically revoked"
        print(f"[PASS] TEST 13: Deactivation deactivated account and revoked all active tokens")

        # -------------------------------------------------------------
        # TEST 14: Activation restores active status
        # -------------------------------------------------------------
        req = factory.post(f"/api/users/{created_admin.id}/activate/")
        force_authenticate(req, user=founder)
        res = UserActivateView.as_view()(req, pk=created_admin.id)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        created_admin.refresh_from_db()
        assert created_admin.is_active is True, "User must be re-activated"
        print(f"[PASS] TEST 14: Activation restored active status (is_active=True)")

        # -------------------------------------------------------------
        # TEST 15: Sole active Founder cannot be deactivated (400 Bad Request)
        # -------------------------------------------------------------
        req = factory.post(f"/api/users/{founder.id}/deactivate/")
        force_authenticate(req, user=founder)
        res = UserDeactivateView.as_view()(req, pk=founder.id)
        assert res.status_code == 400, f"Expected 400, got {res.status_code}: {res.data}"
        founder.refresh_from_db()
        assert founder.is_active is True, "Sole active Founder must remain active"
        print(f"[PASS] TEST 15: Sole active Founder deactivation blocked (HTTP 400)")

        # -------------------------------------------------------------
        # TEST 16: Search and Filter by role & status
        # -------------------------------------------------------------
        req = factory.get(f"/api/users/?search={created_admin.first_name}")
        force_authenticate(req, user=founder)
        res = UserListCreateView.as_view()(req)
        assert res.status_code == 200
        assert any(u["id"] == created_admin.id for u in res.data["data"])

        req_role = factory.get("/api/users/?role=admin")
        force_authenticate(req_role, user=founder)
        res_role = UserListCreateView.as_view()(req_role)
        assert all(u["role"] == "admin" for u in res_role.data["data"])
        print(f"[PASS] TEST 16: Backend filtering by search query and role works correctly")

        # -------------------------------------------------------------
        # TEST 17: User Serializer outputs both camelCase and snake_case
        # -------------------------------------------------------------
        req_detail = factory.get(f"/api/users/{founder.id}/")
        force_authenticate(req_detail, user=founder)
        res_detail = UserDetailView.as_view()(req_detail, pk=founder.id)
        data = res_detail.data["data"]
        assert "dateJoined" in data and "date_joined" in data, "Must output both camelCase and snake_case"
        assert "isActive" in data and "is_active" in data
        assert "restrictions" in data
        print(f"[PASS] TEST 17: Serializer envelope and camelCase/snake_case mapping verified")

        print("=" * 70)
        print("ALL 17 API & RBAC INVARIANT TESTS PASSED SUCCESSFULLY!")
        print("=" * 70)

    finally:
        # Cleanup temporary accounts to keep database baseline intact
        print("\nCleaning up temporary test accounts...")
        for u in temp_accounts:
            try:
                Token.objects.filter(user=u).delete()
                u.delete()
                print(f"  Cleaned up {u.email} (ID {u.id})")
            except Exception as e:
                print(f"  Warning during cleanup of {u.email}: {e}")

        # Verify baseline remains exactly 5 users
        total = User.objects.count()
        print(f"\nBaseline Verification: Total users in database = {total} (Expected: 5)")
        assert total == 5, f"Expected 5 baseline users, got {total}"

if __name__ == "__main__":
    run_tests()
