from unittest.mock import patch

import pytest

from tests.integration.conftest import auth_header


class TestCreateTask:
    def test_create_task_success(self, client, user_token):
        with patch("app.services.task_service.produce"):
            response = client.post(
                "/api/v1/tasks",
                json={"title": "My Task", "critical_level": "high"},
                headers=auth_header(user_token),
            )
        assert response.status_code == 201
        data = response.json
        assert data["title"] == "My Task"
        assert data["critical_level"] == "high"
        assert data["status"] == "todo"

    def test_create_task_requires_auth(self, client):
        response = client.post(
            "/api/v1/tasks",
            json={"title": "Task"},
        )
        assert response.status_code == 401

    def test_create_task_missing_title(self, client, user_token):
        response = client.post(
            "/api/v1/tasks",
            json={"critical_level": "low"},
            headers=auth_header(user_token),
        )
        assert response.status_code == 400


class TestGetTasks:
    def test_get_tasks_returns_own_and_free(self, client, user_token):
        with patch("app.services.task_service.produce"):
            client.post(
                "/api/v1/tasks",
                json={"title": "My Task"},
                headers=auth_header(user_token),
            )

        response = client.get(
            "/api/v1/tasks",
            headers=auth_header(user_token),
        )
        assert response.status_code == 200
        data = response.json
        assert "tasks" in data
        assert "total" in data
        assert "page" in data

    def test_get_tasks_requires_auth(self, client):
        response = client.get("/api/v1/tasks")
        assert response.status_code == 401


class TestGetTask:
    def test_get_own_task(self, client, user_token):
        with patch("app.services.task_service.produce"):
            create_response = client.post(
                "/api/v1/tasks",
                json={"title": "My Task"},
                headers=auth_header(user_token),
            )
        task_id = create_response.json["id"]

        response = client.get(
            f"/api/v1/tasks/{task_id}",
            headers=auth_header(user_token),
        )
        assert response.status_code == 200
        assert response.json["id"] == task_id

    def test_get_nonexistent_task(self, client, user_token):
        import uuid

        response = client.get(
            f"/api/v1/tasks/{uuid.uuid4()}",
            headers=auth_header(user_token),
        )
        assert response.status_code == 404


class TestUpdateTask:
    def test_update_own_task(self, client, user_token):
        with patch("app.services.task_service.produce"):
            create_response = client.post(
                "/api/v1/tasks",
                json={"title": "Original"},
                headers=auth_header(user_token),
            )
        task_id = create_response.json["id"]

        response = client.put(
            f"/api/v1/tasks/{task_id}",
            json={"title": "Updated", "status": "in_progress"},
            headers=auth_header(user_token),
        )
        assert response.status_code == 200
        assert response.json["title"] == "Updated"
        assert response.json["status"] == "in_progress"


class TestDeleteTask:
    def test_delete_own_task(self, client, user_token):
        with patch("app.services.task_service.produce"):
            create_response = client.post(
                "/api/v1/tasks",
                json={"title": "To Delete"},
                headers=auth_header(user_token),
            )
        task_id = create_response.json["id"]

        response = client.delete(
            f"/api/v1/tasks/{task_id}",
            headers=auth_header(user_token),
        )
        assert response.status_code == 204


class TestAssignTask:
    def test_admin_can_assign_task(self, client, admin_token, regular_user):
        with patch("app.services.task_service.produce"):
            create_response = client.post(
                "/api/v1/tasks",
                json={"title": "Free Task"},
                headers=auth_header(admin_token),
            )
        task_id = create_response.json["id"]

        with patch("app.services.task_service.produce"):
            response = client.post(
                f"/api/v1/tasks/{task_id}/assign",
                json={"user_id": str(regular_user.id)},
                headers=auth_header(admin_token),
            )
        assert response.status_code == 200
        assert response.json["assigned_to"]["email"] == "user@example.com"

    def test_regular_user_cannot_assign(self, client, user_token, admin_user):
        import uuid

        response = client.post(
            f"/api/v1/tasks/{uuid.uuid4()}/assign",
            json={"user_id": str(admin_user.id)},
            headers=auth_header(user_token),
        )
        assert response.status_code == 403


class TestPickupTask:
    def test_user_can_pickup_free_task(self, client, admin_token, user_token):
        with patch("app.services.task_service.produce"):
            create_response = client.post(
                "/api/v1/tasks",
                json={"title": "Free Task"},
                headers=auth_header(admin_token),
            )
        task_id = create_response.json["id"]

        with patch("app.services.task_service.produce"):
            response = client.post(
                f"/api/v1/tasks/{task_id}/pickup",
                headers=auth_header(user_token),
            )
        assert response.status_code == 200
        assert response.json["assigned_to"]["email"] == "user@example.com"

    def test_cannot_pickup_assigned_task(self, client, user_token, admin_token):
        with patch("app.services.task_service.produce"):
            create_response = client.post(
                "/api/v1/tasks",
                json={"title": "Free Task"},
                headers=auth_header(admin_token),
            )
        task_id = create_response.json["id"]

        with patch("app.services.task_service.produce"):
            client.post(
                f"/api/v1/tasks/{task_id}/pickup",
                headers=auth_header(user_token),
            )
            # Try to pick up same task again
            response = client.post(
                f"/api/v1/tasks/{task_id}/pickup",
                headers=auth_header(user_token),
            )
        assert response.status_code == 400
