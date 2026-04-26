import uuid
from unittest.mock import MagicMock, patch

import pytest

from app.models.task import CriticalLevel, Task, TaskStatus
from app.models.user import User, UserRole


@pytest.fixture
def regular_user():
    user = MagicMock(spec=User)
    user.id = uuid.uuid4()
    user.email = "user@example.com"
    user.name = "Regular User"
    user.role = UserRole.USER
    return user


@pytest.fixture
def admin_user():
    user = MagicMock(spec=User)
    user.id = uuid.uuid4()
    user.email = "admin@example.com"
    user.name = "Admin User"
    user.role = UserRole.ADMIN
    return user


@pytest.fixture
def mock_task(regular_user):
    task = MagicMock(spec=Task)
    task.id = uuid.uuid4()
    task.title = "Test Task"
    task.description = "A test task"
    task.critical_level = CriticalLevel.LOW
    task.status = TaskStatus.TODO
    task.created_by_id = regular_user.id
    task.assigned_to_id = regular_user.id
    task.assigned_to = regular_user
    return task


class TestCreateTask:
    def test_create_task_success(self, app, regular_user):
        with app.app_context():
            with (
                patch("app.services.task_service.User") as MockUser,
                patch("app.services.task_service.Task") as MockTask,
                patch("app.services.task_service.db") as mock_db,
                patch("app.services.task_service.produce"),
            ):
                MockUser.query.filter_by.return_value.first.return_value = None
                mock_task_instance = MagicMock()
                mock_task_instance.id = uuid.uuid4()
                mock_task_instance.assigned_to_id = None
                MockTask.return_value = mock_task_instance

                from app.services.task_service import create_task

                task = create_task(
                    regular_user,
                    {"title": "New Task", "critical_level": "low"},
                )

                mock_db.session.add.assert_called_once()
                mock_db.session.commit.assert_called_once()

    def test_create_task_with_invalid_assignee(self, app, regular_user):
        with app.app_context():
            with patch("app.services.task_service.User") as MockUser:
                MockUser.query.filter_by.return_value.first.return_value = None

                from app.services.task_service import create_task

                with pytest.raises(ValueError, match="Assigned user not found"):
                    create_task(
                        regular_user,
                        {
                            "title": "Task",
                            "assigned_to_id": str(uuid.uuid4()),
                        },
                    )


class TestUpdateTask:
    def test_update_own_task_success(self, app, regular_user, mock_task):
        with app.app_context():
            with (
                patch("app.services.task_service.Task") as MockTask,
                patch("app.services.task_service.db") as mock_db,
            ):
                MockTask.query.filter_by.return_value.first.return_value = mock_task

                from app.services.task_service import update_task

                task = update_task(
                    str(mock_task.id),
                    regular_user,
                    {"title": "Updated Title", "status": "in_progress"},
                )

                mock_db.session.commit.assert_called_once()

    def test_update_other_users_task_forbidden(self, app, regular_user, mock_task):
        with app.app_context():
            other_user_id = uuid.uuid4()
            mock_task.assigned_to_id = other_user_id

            with patch("app.services.task_service.Task") as MockTask:
                MockTask.query.filter_by.return_value.first.return_value = mock_task

                from app.services.task_service import update_task

                with pytest.raises(PermissionError, match="You can only update your own tasks"):
                    update_task(
                        str(mock_task.id), regular_user, {"title": "Hacked"}
                    )

    def test_admin_can_update_any_task(self, app, admin_user, mock_task):
        with app.app_context():
            with (
                patch("app.services.task_service.Task") as MockTask,
                patch("app.services.task_service.db") as mock_db,
            ):
                MockTask.query.filter_by.return_value.first.return_value = mock_task

                from app.services.task_service import update_task

                update_task(
                    str(mock_task.id), admin_user, {"title": "Admin Update"}
                )
                mock_db.session.commit.assert_called_once()


class TestDeleteTask:
    def test_delete_own_task_success(self, app, regular_user, mock_task):
        with app.app_context():
            with (
                patch("app.services.task_service.Task") as MockTask,
                patch("app.services.task_service.db") as mock_db,
            ):
                MockTask.query.filter_by.return_value.first.return_value = mock_task

                from app.services.task_service import delete_task

                delete_task(str(mock_task.id), regular_user)
                mock_db.session.delete.assert_called_once_with(mock_task)

    def test_delete_other_users_task_forbidden(self, app, regular_user, mock_task):
        with app.app_context():
            mock_task.assigned_to_id = uuid.uuid4()

            with patch("app.services.task_service.Task") as MockTask:
                MockTask.query.filter_by.return_value.first.return_value = mock_task

                from app.services.task_service import delete_task

                with pytest.raises(PermissionError):
                    delete_task(str(mock_task.id), regular_user)


class TestAssignTask:
    def test_assign_task_admin_success(self, app, admin_user, mock_task):
        with app.app_context():
            assignee = MagicMock(spec=User)
            assignee.id = uuid.uuid4()
            assignee.email = "assignee@example.com"
            assignee.name = "Assignee"

            with (
                patch("app.services.task_service.Task") as MockTask,
                patch("app.services.task_service.User") as MockUser,
                patch("app.services.task_service.db") as mock_db,
                patch("app.services.task_service.produce"),
            ):
                MockTask.query.filter_by.return_value.first.return_value = mock_task
                MockUser.query.filter_by.return_value.first.return_value = assignee

                from app.services.task_service import assign_task

                assign_task(str(mock_task.id), admin_user, str(assignee.id))
                mock_db.session.commit.assert_called_once()

    def test_assign_task_non_admin_forbidden(self, app, regular_user, mock_task):
        with app.app_context():
            from app.services.task_service import assign_task

            with pytest.raises(PermissionError, match="Only admins can assign tasks"):
                assign_task(str(mock_task.id), regular_user, str(uuid.uuid4()))


class TestPickupTask:
    def test_pickup_free_task_success(self, app, regular_user, mock_task):
        with app.app_context():
            mock_task.assigned_to_id = None

            with (
                patch("app.services.task_service.Task") as MockTask,
                patch("app.services.task_service.db") as mock_db,
                patch("app.services.task_service.produce"),
            ):
                MockTask.query.filter_by.return_value.first.return_value = mock_task

                from app.services.task_service import pickup_task

                pickup_task(str(mock_task.id), regular_user)
                mock_db.session.commit.assert_called_once()

    def test_pickup_already_assigned_task(self, app, regular_user, mock_task):
        with app.app_context():
            mock_task.assigned_to_id = uuid.uuid4()

            with patch("app.services.task_service.Task") as MockTask:
                MockTask.query.filter_by.return_value.first.return_value = mock_task

                from app.services.task_service import pickup_task

                with pytest.raises(ValueError, match="Task is already assigned"):
                    pickup_task(str(mock_task.id), regular_user)
