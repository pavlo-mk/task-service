import uuid
from typing import Any

import structlog
from sqlalchemy import or_

from app.extensions import db
from app.models.task import CriticalLevel, Task, TaskStatus
from app.models.user import User, UserRole
from app.services.kafka_producer import produce

logger = structlog.get_logger()

TASK_CREATED_TOPIC = "task.created"
TASK_ASSIGNED_TOPIC = "task.assigned"


def get_tasks(
    user: User,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
    critical_level: str | None = None,
    filter_type: str = "all",
) -> Any:
    if user.role == UserRole.ADMIN:
        query = Task.query
    elif filter_type == "mine":
        query = Task.query.filter(Task.assigned_to_id == user.id)
    elif filter_type == "free":
        query = Task.query.filter(Task.assigned_to_id.is_(None))
    else:
        query = Task.query.filter(
            or_(Task.assigned_to_id == user.id, Task.assigned_to_id.is_(None))
        )

    if status:
        query = query.filter(Task.status == TaskStatus(status))
    if critical_level:
        query = query.filter(Task.critical_level == CriticalLevel(critical_level))

    return query.order_by(Task.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def create_task(user: User, data: dict) -> Task:
    assigned_to_id = data.get("assigned_to_id")
    if assigned_to_id:
        assignee = User.query.filter_by(id=assigned_to_id, is_active=True).first()
        if not assignee:
            raise ValueError("Assigned user not found")

    task = Task(
        title=data["title"],
        description=data.get("description"),
        critical_level=CriticalLevel(data.get("critical_level", CriticalLevel.LOW)),
        created_by_id=user.id,
        assigned_to_id=assigned_to_id,
    )
    db.session.add(task)
    db.session.commit()

    if task.assigned_to_id:
        produce(
            TASK_CREATED_TOPIC,
            {
                "event_type": "task.created",
                "task_id": str(task.id),
                "title": task.title,
                "critical_level": task.critical_level.value,
                "assigned_to_email": task.assigned_to.email,
                "assigned_to_name": task.assigned_to.name,
            },
        )

    logger.info("Task created", task_id=str(task.id), user_id=str(user.id))
    return task


def get_task(task_id: str, user: User) -> Task:
    task = Task.query.filter_by(id=task_id).first()
    if not task:
        raise LookupError("Task not found")

    if user.role != UserRole.ADMIN:
        if task.assigned_to_id != user.id and task.assigned_to_id is not None:
            raise PermissionError("Access denied")

    return task


def update_task(task_id: str, user: User, data: dict) -> Task:
    task = Task.query.filter_by(id=task_id).first()
    if not task:
        raise LookupError("Task not found")

    if task.assigned_to_id != user.id and user.role != UserRole.ADMIN:
        raise PermissionError("You can only update your own tasks")

    if "title" in data and data["title"] is not None:
        task.title = data["title"]
    if "description" in data:
        task.description = data["description"]
    if "critical_level" in data and data["critical_level"] is not None:
        task.critical_level = CriticalLevel(data["critical_level"])
    if "status" in data and data["status"] is not None:
        task.status = TaskStatus(data["status"])

    db.session.commit()
    logger.info("Task updated", task_id=str(task.id), user_id=str(user.id))
    return task


def delete_task(task_id: str, user: User) -> None:
    task = Task.query.filter_by(id=task_id).first()
    if not task:
        raise LookupError("Task not found")

    if task.assigned_to_id != user.id and user.role != UserRole.ADMIN:
        raise PermissionError("You can only delete your own tasks")

    db.session.delete(task)
    db.session.commit()
    logger.info("Task deleted", task_id=task_id, user_id=str(user.id))


def assign_task(task_id: str, admin: User, assignee_id: str) -> Task:
    if admin.role != UserRole.ADMIN:
        raise PermissionError("Only admins can assign tasks")

    task = Task.query.filter_by(id=task_id).first()
    if not task:
        raise LookupError("Task not found")

    assignee = User.query.filter_by(id=assignee_id, is_active=True).first()
    if not assignee:
        raise LookupError("User not found")

    task.assigned_to_id = uuid.UUID(assignee_id)
    db.session.commit()

    produce(
        TASK_ASSIGNED_TOPIC,
        {
            "event_type": "task.assigned",
            "task_id": str(task.id),
            "title": task.title,
            "critical_level": task.critical_level.value,
            "assigned_to_email": assignee.email,
            "assigned_to_name": assignee.name,
        },
    )

    logger.info(
        "Task assigned", task_id=str(task.id), assignee_id=assignee_id
    )
    return task


def pickup_task(task_id: str, user: User) -> Task:
    task = Task.query.filter_by(id=task_id).first()
    if not task:
        raise LookupError("Task not found")

    if task.assigned_to_id is not None:
        raise ValueError("Task is already assigned")

    task.assigned_to_id = user.id
    db.session.commit()

    produce(
        TASK_ASSIGNED_TOPIC,
        {
            "event_type": "task.assigned",
            "task_id": str(task.id),
            "title": task.title,
            "critical_level": task.critical_level.value,
            "assigned_to_email": user.email,
            "assigned_to_name": user.name,
        },
    )

    logger.info("Task picked up", task_id=str(task.id), user_id=str(user.id))
    return task
