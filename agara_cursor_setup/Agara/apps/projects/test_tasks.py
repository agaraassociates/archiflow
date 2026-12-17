from datetime import date
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.services import create_client
from apps.projects.constants import ProjectStatus, TaskColumn, TaskPriority
from apps.projects.models import Project, ProjectTask
from apps.projects.selectors import get_project_task, list_project_tasks
from apps.projects.services import (
    InvalidProjectError,
    ProjectNotFoundError,
    ProjectPermanentDeleteBlockedError,
    ProjectTaskNotFoundError,
    create_project,
    create_project_task,
    permanent_delete_project,
    soft_delete_project,
    soft_delete_project_task,
    update_project_task,
)


class ProjectTaskServiceAndSelectorTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin.tasks@agaraprojects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Task Test Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Task Progress Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 30,
            },
            request=None,
        )
        self.other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Other Unrelated Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 10,
            },
            request=None,
        )

    def test_create_task_success(self):
        task_data = {
            "title": "Install electrical conduits",
            "description": "Ground floor wiring pipes",
            "column": TaskColumn.TODO,
            "priority": TaskPriority.HIGH,
            "assignee": "Shree Electricals",
            "due_date": date(2026, 12, 1),
            "order": 1,
        }
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data=task_data,
        )

        self.assertIsNotNone(task.pk)
        self.assertEqual(task.project_id, self.project.pk)
        self.assertEqual(task.title, "Install electrical conduits")
        self.assertEqual(task.description, "Ground floor wiring pipes")
        self.assertEqual(task.column, TaskColumn.TODO)
        self.assertEqual(task.priority, TaskPriority.HIGH)
        self.assertEqual(task.assignee, "Shree Electricals")
        self.assertEqual(task.due_date, date(2026, 12, 1))
        self.assertEqual(task.order, 1)
        self.assertFalse(task.is_deleted)

        # Confirm project progress is not modified
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 30)

    def test_create_task_creates_audit_log(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Audit Test Task"},
        )

        audit = AuditLog.objects.filter(
            entity_type="ProjectTask",
            entity_id=str(task.pk),
            action=AuditAction.CREATE,
        ).first()

        self.assertIsNotNone(audit)
        self.assertEqual(audit.user_id, self.admin.pk)
        self.assertEqual(audit.new_value["title"], "Audit Test Task")
        self.assertEqual(audit.new_value["project_id"], self.project.pk)

    def test_update_task_details_and_audit(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Initial Title", "priority": TaskPriority.LOW},
        )

        updated_task = update_project_task(
            user=self.admin,
            task=task,
            validated_data={
                "title": "Updated Title",
                "description": "New description",
                "priority": TaskPriority.HIGH,
                "assignee": "Patil Constructions",
                "due_date": date(2026, 12, 15),
            },
        )

        self.assertEqual(updated_task.title, "Updated Title")
        self.assertEqual(updated_task.description, "New description")
        self.assertEqual(updated_task.priority, TaskPriority.HIGH)
        self.assertEqual(updated_task.assignee, "Patil Constructions")
        self.assertEqual(updated_task.due_date, date(2026, 12, 15))

        # Verify update audit log
        audit = AuditLog.objects.filter(
            entity_type="ProjectTask",
            entity_id=str(task.pk),
            action=AuditAction.UPDATE,
        ).order_by("-created_at").first()

        self.assertIsNotNone(audit)
        self.assertEqual(audit.old_value["title"], "Initial Title")
        self.assertEqual(audit.new_value["title"], "Updated Title")

        # Confirm progress invariant
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 30)

    def test_move_task_between_columns(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Moveable Task", "column": TaskColumn.TODO},
        )
        self.assertEqual(task.column, TaskColumn.TODO)

        # Move to IN_PROGRESS
        update_project_task(
            user=self.admin,
            task=task,
            validated_data={"column": TaskColumn.IN_PROGRESS},
        )
        task.refresh_from_db()
        self.assertEqual(task.column, TaskColumn.IN_PROGRESS)

        # Move to DONE
        update_project_task(
            user=self.admin,
            task=task,
            validated_data={"column": TaskColumn.DONE},
        )
        task.refresh_from_db()
        self.assertEqual(task.column, TaskColumn.DONE)

        # Confirm progress remains untouched even when tasks move to DONE
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 30)

    def test_update_task_order(self):
        task1 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task 1", "order": 0},
        )
        task2 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task 2", "order": 1},
        )

        update_project_task(
            user=self.admin,
            task=task1,
            validated_data={"order": 10},
        )
        task1.refresh_from_db()
        self.assertEqual(task1.order, 10)

    def test_soft_delete_task(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task to delete"},
        )

        soft_delete_project_task(user=self.admin, task=task)
        task.refresh_from_db()

        self.assertTrue(task.is_deleted)
        self.assertIsNotNone(task.deleted_at)
        self.assertEqual(task.deleted_by_id, self.admin.pk)

        # Check delete audit log
        audit = AuditLog.objects.filter(
            entity_type="ProjectTask",
            entity_id=str(task.pk),
            action=AuditAction.DELETE,
        ).first()

        self.assertIsNotNone(audit)
        self.assertEqual(audit.old_value["title"], "Task to delete")

        # Confirm progress invariant
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 30)

    def test_soft_deleted_tasks_excluded_from_active_selectors(self):
        task1 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Active Task 1", "order": 1},
        )
        task2 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Deleted Task 2", "order": 2},
        )

        soft_delete_project_task(user=self.admin, task=task2)

        # Selector list_project_tasks
        tasks = list(list_project_tasks(self.project.pk, user=self.admin))
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].pk, task1.pk)

        # Selector get_project_task
        self.assertIsNotNone(get_project_task(task1.pk, user=self.admin))
        self.assertIsNone(get_project_task(task2.pk, user=self.admin))

        # Manager check
        self.assertEqual(ProjectTask.objects.filter(project=self.project).count(), 1)
        self.assertEqual(ProjectTask.all_objects.filter(project=self.project).count(), 2)

    def test_project_scoped_task_retrieval(self):
        task1 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Project 1 Task", "column": TaskColumn.TODO, "order": 2},
        )
        task2 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Project 1 Task 2", "column": TaskColumn.TODO, "order": 1},
        )
        task3 = create_project_task(
            user=self.admin,
            project_id=self.other_project.pk,
            validated_data={"title": "Other Project Task", "column": TaskColumn.TODO, "order": 1},
        )

        p1_tasks = list(list_project_tasks(self.project.pk, user=self.admin))
        self.assertEqual(len(p1_tasks), 2)
        # Verify ordering: order 1 comes before order 2
        self.assertEqual(p1_tasks[0].pk, task2.pk)
        self.assertEqual(p1_tasks[1].pk, task1.pk)

        p2_tasks = list(list_project_tasks(self.other_project.pk, user=self.admin))
        self.assertEqual(len(p2_tasks), 1)
        self.assertEqual(p2_tasks[0].pk, task3.pk)

        # Column filter
        in_prog = list(list_project_tasks(self.project.pk, column=TaskColumn.IN_PROGRESS, user=self.admin))
        self.assertEqual(len(in_prog), 0)

    def test_task_operations_preserve_progress_percent(self):
        self.project.progress_percent = 45
        self.project.save(update_fields=["progress_percent"])

        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task", "column": TaskColumn.TODO},
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 45)

        update_project_task(
            user=self.admin,
            task=task,
            validated_data={"column": TaskColumn.DONE},
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 45)

        soft_delete_project_task(user=self.admin, task=task)
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 45)

    def test_permanent_project_deletion_blocked_when_active_tasks_exist(self):
        create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Active Task Blocking Perm Delete"},
        )

        # Soft delete project
        soft_delete_project(user=self.admin, project=self.project)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_deleted)

        # Attempt permanent delete
        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.admin, project_id=self.project.pk)

        self.assertIn("project task", str(ctx.exception))
        self.assertTrue(Project.all_objects.filter(pk=self.project.pk).exists())

    def test_permanent_project_deletion_blocked_when_only_soft_deleted_tasks_exist(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Soft Deleted Task Blocking Perm Delete"},
        )
        soft_delete_project_task(user=self.admin, task=task)
        task.refresh_from_db()
        self.assertTrue(task.is_deleted)

        # Soft delete project
        soft_delete_project(user=self.admin, project=self.project)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_deleted)

        # Attempt permanent delete: must be blocked because all_objects is used!
        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.admin, project_id=self.project.pk)

        self.assertIn("project task", str(ctx.exception))
        self.assertTrue(Project.all_objects.filter(pk=self.project.pk).exists())

    def test_prevent_cross_project_task_reassignment(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Reassignment Test Task"},
        )

        with self.assertRaises(InvalidProjectError):
            update_project_task(
                user=self.admin,
                task=task,
                validated_data={"project": self.other_project},
            )

    def test_cannot_create_task_on_nonexistent_or_deleted_project(self):
        with self.assertRaises(ProjectNotFoundError):
            create_project_task(
                user=self.admin,
                project_id=999999,
                validated_data={"title": "Ghost Project Task"},
            )

        soft_delete_project(user=self.admin, project=self.project)
        with self.assertRaises(ProjectNotFoundError):
            create_project_task(
                user=self.admin,
                project_id=self.project.pk,
                validated_data={"title": "Deleted Project Task"},
            )


class ProjectTaskAPITests(APITestCase):
    def setUp(self):
        # 1. Founder user
        self.founder = User.objects.create_superuser(
            email="founder.api@agaraprojects.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        # 2. Admin user
        self.admin = User.objects.create_superuser(
            email="admin.api@agaraprojects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # 3. Client record & Client user
        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "API Test Client"},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client.api@agaraprojects.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
            is_superuser=False,
        )
        self.client_token = Token.objects.create(user=self.client_user)
        self.client_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_token.key}"}

        # 4. Project
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "API Test Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 35,
            },
            request=None,
        )

        # 5. Other Project
        self.other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Other API Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 50,
            },
            request=None,
        )

    def test_01_founder_can_get_project_tasks(self):
        create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Founder Task 1"},
        )
        url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["data"][0]["title"], "Founder Task 1")

    def test_02_admin_can_get_project_tasks(self):
        create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Admin Task 1"},
        )
        url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["data"][0]["title"], "Admin Task 1")

    def test_03_founder_can_post_task(self):
        url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        payload = {
            "title": "New Founder Task",
            "description": "Created by Founder",
            "column": TaskColumn.TODO,
            "priority": TaskPriority.HIGH,
            "assignee": "Founder Contractor",
            "order": 1,
        }
        resp = self.client.post(url, payload, format="json", **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["data"]["title"], "New Founder Task")
        self.assertEqual(resp.data["data"]["priority"], TaskPriority.HIGH)
        self.assertEqual(resp.data["data"]["column"], TaskColumn.TODO)

    def test_04_admin_can_post_task(self):
        url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        payload = {
            "title": "New Admin Task",
            "description": "Created by Admin",
            "column": TaskColumn.IN_PROGRESS,
            "priority": TaskPriority.MEDIUM,
            "assignee": "Civil Team",
            "order": 2,
        }
        resp = self.client.post(url, payload, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["data"]["title"], "New Admin Task")
        self.assertEqual(resp.data["data"]["column"], TaskColumn.IN_PROGRESS)

    def test_05_founder_can_get_task_details(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Detail Task"},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})
        resp = self.client.get(url, **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["data"]["id"], task.pk)
        self.assertEqual(resp.data["data"]["title"], "Detail Task")

    def test_06_admin_can_patch_task_details(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Original Title", "priority": TaskPriority.LOW},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})
        resp = self.client.patch(url, {"title": "Updated Title", "priority": TaskPriority.HIGH}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["data"]["title"], "Updated Title")
        self.assertEqual(resp.data["data"]["priority"], TaskPriority.HIGH)

    def test_07_task_can_be_moved_between_columns_using_patch(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Kanban Column Task", "column": TaskColumn.TODO},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})

        # Move to inspection
        resp = self.client.patch(url, {"column": TaskColumn.INSPECTION}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["column"], TaskColumn.INSPECTION)

        # Move to done
        resp2 = self.client.patch(url, {"column": TaskColumn.DONE}, format="json", **self.admin_auth)
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(resp2.data["data"]["column"], TaskColumn.DONE)

    def test_08_task_order_can_be_updated_using_patch(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Reorder Task", "order": 0},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})
        resp = self.client.patch(url, {"order": 9}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["order"], 9)

    def test_09_founder_and_admin_can_soft_delete_task_using_delete(self):
        task1 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task 1 to delete"},
        )
        task2 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task 2 to delete"},
        )

        # Founder deletes task1
        url1 = reverse("task-detail", kwargs={"task_id": task1.pk})
        resp1 = self.client.delete(url1, **self.founder_auth)
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertTrue(resp1.data["success"])

        # Admin deletes task2
        url2 = reverse("task-detail", kwargs={"task_id": task2.pk})
        resp2 = self.client.delete(url2, **self.admin_auth)
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertTrue(resp2.data["success"])

        # Confirm both are soft-deleted, not physically deleted
        self.assertTrue(ProjectTask.all_objects.get(pk=task1.pk).is_deleted)
        self.assertTrue(ProjectTask.all_objects.get(pk=task2.pk).is_deleted)

    def test_10_deleted_tasks_do_not_appear_in_active_get_responses(self):
        task1 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Active Task"},
        )
        task2 = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Deleted Task"},
        )
        soft_delete_project_task(user=self.admin, task=task2)

        # List endpoint excludes soft-deleted
        list_url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        resp_list = self.client.get(list_url, **self.admin_auth)
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_list.data["count"], 1)
        self.assertEqual(resp_list.data["data"][0]["id"], task1.pk)

        # Detail endpoint returns 404 for soft-deleted
        detail_url = reverse("task-detail", kwargs={"task_id": task2.pk})
        resp_detail = self.client.get(detail_url, **self.admin_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_11_client_receives_http_403_on_project_task_list_get(self):
        url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_12_client_receives_http_403_on_project_task_post(self):
        url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        payload = {"title": "Client Attempted Task"}
        resp = self.client.post(url, payload, format="json", **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_13_client_receives_http_403_on_task_detail_get(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task for Client Forbidden Check"},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})
        resp = self.client.get(url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_14_client_receives_http_403_on_task_patch(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task for Client Patch Check"},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})
        resp = self.client.patch(url, {"title": "Client Malicious Edit"}, format="json", **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_15_client_receives_http_403_on_task_delete(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Task for Client Delete Check"},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})
        resp = self.client.delete(url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_16_unauthenticated_requests_receive_http_401(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Unauth Test Task"},
        )
        list_url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        detail_url = reverse("task-detail", kwargs={"task_id": task.pk})

        self.assertEqual(self.client.get(list_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(list_url, {"title": "X"}).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.patch(detail_url, {"title": "X"}).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_17_cross_project_isolation_on_task_operations(self):
        # Deleted project returns 404
        soft_delete_project(user=self.admin, project=self.other_project)
        url_deleted = reverse("project-task-list-create", kwargs={"project_id": self.other_project.pk})
        resp_get = self.client.get(url_deleted, **self.admin_auth)
        self.assertEqual(resp_get.status_code, status.HTTP_404_NOT_FOUND)

        resp_post = self.client.post(url_deleted, {"title": "New Task"}, format="json", **self.admin_auth)
        self.assertEqual(resp_post.status_code, status.HTTP_404_NOT_FOUND)

        # Invalid non-existent project returns 404
        url_invalid = reverse("project-task-list-create", kwargs={"project_id": 999999})
        self.assertEqual(self.client.get(url_invalid, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

    def test_18_invalid_column_and_priority_values_are_rejected(self):
        url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})

        # Invalid column in POST
        resp = self.client.post(url, {"title": "Task", "column": "invalid_column"}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("column", resp.data["errors"])

        # Invalid priority in POST
        resp2 = self.client.post(url, {"title": "Task", "priority": "urgent_critical"}, format="json", **self.admin_auth)
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("priority", resp2.data["errors"])

        # Invalid column query parameter in GET
        resp3 = self.client.get(f"{url}?column=bogus_col", **self.admin_auth)
        self.assertEqual(resp3.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("column", resp3.data["errors"])

    def test_19_patch_cannot_change_project_ownership(self):
        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Ownership Task"},
        )
        url = reverse("task-detail", kwargs={"task_id": task.pk})

        resp = self.client.patch(url, {"project": self.other_project.pk}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project", resp.data["errors"])

        resp2 = self.client.patch(url, {"project_id": self.other_project.pk}, format="json", **self.admin_auth)
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project", resp2.data["errors"])

        task.refresh_from_db()
        self.assertEqual(task.project_id, self.project.pk)

    def test_20_task_api_operations_do_not_change_project_progress_percent(self):
        initial_progress = self.project.progress_percent
        self.assertEqual(initial_progress, 35)

        list_url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})

        # 1. POST task
        resp1 = self.client.post(list_url, {"title": "Progress Test Task", "column": TaskColumn.TODO}, format="json", **self.admin_auth)
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)
        task_id = resp1.data["data"]["id"]
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, initial_progress)

        # 2. PATCH task to DONE
        detail_url = reverse("task-detail", kwargs={"task_id": task_id})
        resp2 = self.client.patch(detail_url, {"column": TaskColumn.DONE}, format="json", **self.admin_auth)
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, initial_progress)

        # 3. PATCH task order
        resp3 = self.client.patch(detail_url, {"order": 5}, format="json", **self.admin_auth)
        self.assertEqual(resp3.status_code, status.HTTP_200_OK)
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, initial_progress)

        # 4. DELETE task
        resp4 = self.client.delete(detail_url, **self.admin_auth)
        self.assertEqual(resp4.status_code, status.HTTP_200_OK)
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, initial_progress)

    def test_21_nested_project_task_detail_route_get_patch_delete_and_scoping(self):
        task_a = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Nested Project Task A", "column": TaskColumn.TODO},
        )
        task_b = create_project_task(
            user=self.admin,
            project_id=self.other_project.pk,
            validated_data={"title": "Other Project Task B", "column": TaskColumn.TODO},
        )

        valid_nested_url = reverse(
            "project-task-detail",
            kwargs={"project_id": self.project.pk, "task_id": task_a.pk},
        )
        get_resp = self.client.get(valid_nested_url, **self.admin_auth)
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.data["data"]["id"], task_a.pk)
        self.assertEqual(get_resp.data["data"]["project"], self.project.pk)

        patch_resp = self.client.patch(
            valid_nested_url,
            {"title": "Nested Task A Updated", "column": TaskColumn.IN_PROGRESS},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        task_a.refresh_from_db()
        self.assertEqual(task_a.title, "Nested Task A Updated")
        self.assertEqual(task_a.column, TaskColumn.IN_PROGRESS)

        # Mismatched project/task pair must return 404 without mutating or deleting task_b
        mismatched_url = reverse(
            "project-task-detail",
            kwargs={"project_id": self.project.pk, "task_id": task_b.pk},
        )
        self.assertEqual(self.client.get(mismatched_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(
                mismatched_url,
                {"title": "Cross Project Hijack"},
                format="json",
                **self.admin_auth,
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.delete(mismatched_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)
        task_b.refresh_from_db()
        self.assertEqual(task_b.title, "Other Project Task B")
        self.assertFalse(task_b.is_deleted)

        # Non-existent project or task ID returns 404
        missing_project_url = reverse(
            "project-task-detail",
            kwargs={"project_id": 999999, "task_id": task_b.pk},
        )
        missing_task_url = reverse(
            "project-task-detail",
            kwargs={"project_id": self.project.pk, "task_id": 999999},
        )
        self.assertEqual(self.client.get(missing_project_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(missing_task_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

        # DELETE via valid nested route soft-deletes task_a
        del_resp = self.client.delete(valid_nested_url, **self.admin_auth)
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        task_a.refresh_from_db()
        self.assertTrue(task_a.is_deleted)

        # Top-level /api/tasks/<task_id>/ route remains compatible
        top_level_url = reverse("task-detail", kwargs={"task_id": task_b.pk})
        self.assertEqual(self.client.get(top_level_url, **self.admin_auth).status_code, status.HTTP_200_OK)
        top_patch = self.client.patch(
            top_level_url,
            {"title": "Top Level Updated"},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(top_patch.status_code, status.HTTP_200_OK)

    def test_22_nested_project_task_detail_route_enforces_permissions(self):
        from rest_framework.authtoken.models import Token
        from apps.accounts.models import User, UserRole

        task = create_project_task(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Auth Checked Nested Task"},
        )
        nested_url = reverse(
            "project-task-detail",
            kwargs={"project_id": self.project.pk, "task_id": task.pk},
        )

        # Unauthenticated -> 401
        self.assertEqual(self.client.get(nested_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.patch(nested_url, {"title": "Anon"}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(self.client.delete(nested_url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Admin without site_progress permissions -> 403
        no_perm_admin = User.objects.create_user(
            email="nested-task-no-perm@test.com",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={},
        )
        no_perm_token = Token.objects.create(user=no_perm_admin)
        no_perm_auth = {"HTTP_AUTHORIZATION": f"Token {no_perm_token.key}"}
        self.assertEqual(self.client.get(nested_url, **no_perm_auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(nested_url, {"title": "NoPerm"}, format="json", **no_perm_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(nested_url, **no_perm_auth).status_code, status.HTTP_403_FORBIDDEN)

        # Admin with view-only -> GET 200, PATCH/DELETE 403
        view_only_admin = User.objects.create_user(
            email="nested-task-view-only@test.com",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"site_progress.view": True},
        )
        view_only_token = Token.objects.create(user=view_only_admin)
        view_only_auth = {"HTTP_AUTHORIZATION": f"Token {view_only_token.key}"}
        self.assertEqual(self.client.get(nested_url, **view_only_auth).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.patch(nested_url, {"title": "ViewOnly"}, format="json", **view_only_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(nested_url, **view_only_auth).status_code, status.HTTP_403_FORBIDDEN)

        # Client user -> 403
        self.assertEqual(self.client.get(nested_url, **self.client_auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(nested_url, {"title": "Client"}, format="json", **self.client_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(nested_url, **self.client_auth).status_code, status.HTTP_403_FORBIDDEN)

    def test_23_tasks_single_permission_admin_splits(self):
        """M5 Category B: verify site_progress.view-only vs site_progress.manage-only vs calendar.* on list, nested detail, and flat detail."""
        manage_only_admin = User.objects.create_user(
            email="task-manage-only@test.com",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"site_progress.manage": True},
        )
        view_only_admin = User.objects.create_user(
            email="task-view-only-m5@test.com",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"site_progress.view": True},
        )
        cal_only_admin = User.objects.create_user(
            email="task-cal-only-m5@test.com",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"calendar.view": True, "calendar.manage": True},
        )
        empty_admin = User.objects.create_user(
            email="task-empty-m5@test.com",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={},
        )
        h_manage = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=manage_only_admin).key}"}
        h_view = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=view_only_admin).key}"}
        h_cal = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=cal_only_admin).key}"}
        h_empty = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=empty_admin).key}"}

        list_url = reverse("project-task-list-create", kwargs={"project_id": self.project.pk})
        task_obj = create_project_task(
            user=manage_only_admin,
            project_id=self.project.pk,
            validated_data={"title": "M5 Split Task", "column": TaskColumn.TODO},
        )
        nested_url = reverse("project-task-detail", kwargs={"project_id": self.project.pk, "task_id": task_obj.pk})
        flat_url = reverse("task-detail", kwargs={"task_id": task_obj.pk})

        # GET: site_progress.view succeeds; manage-only, calendar.*, empty -> 403
        for url in (list_url, nested_url, flat_url):
            self.assertEqual(self.client.get(url, **h_view).status_code, status.HTTP_200_OK)
            for denied_h in (h_manage, h_cal, h_empty):
                self.assertEqual(self.client.get(url, **denied_h).status_code, status.HTTP_403_FORBIDDEN)

        # POST / PATCH / DELETE: site_progress.manage-only succeeds; view-only, calendar.*, empty -> 403
        for denied_h in (h_view, h_cal, h_empty):
            self.assertEqual(
                self.client.post(list_url, {"title": "Denied Task", "column": TaskColumn.TODO}, format="json", **denied_h).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(flat_url, {"title": "Denied"}, format="json", **denied_h).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.delete(flat_url, **denied_h).status_code, status.HTTP_403_FORBIDDEN)

        created = self.client.post(
            list_url,
            {"title": "Created By ManageOnly", "column": TaskColumn.TODO},
            format="json",
            **h_manage,
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        t2_nested = reverse("project-task-detail", kwargs={"project_id": self.project.pk, "task_id": created.data["data"]["id"]})
        self.assertEqual(
            self.client.patch(t2_nested, {"title": "Patched ManageOnly"}, format="json", **h_manage).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.delete(t2_nested, **h_manage).status_code, status.HTTP_200_OK)


