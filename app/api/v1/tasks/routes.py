from flask import request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flask_restx import Namespace, Resource, fields
from pydantic import ValidationError

from app.services import auth_service, task_service

tasks_ns = Namespace("tasks", description="Task management", path="/tasks")

task_model = tasks_ns.model(
    "Task",
    {
        "title": fields.String(required=True, example="Fix login bug"),
        "description": fields.String(example="Users cannot log in on Safari"),
        "critical_level": fields.String(
            enum=["low", "medium", "high", "critical"], example="high"
        ),
        "assigned_to_id": fields.String(example="uuid-of-user"),
    },
)

update_task_model = tasks_ns.model(
    "UpdateTask",
    {
        "title": fields.String(example="Updated title"),
        "description": fields.String(example="Updated description"),
        "critical_level": fields.String(
            enum=["low", "medium", "high", "critical"], example="medium"
        ),
        "status": fields.String(
            enum=["todo", "in_progress", "done", "cancelled"], example="in_progress"
        ),
    },
)

assign_model = tasks_ns.model(
    "AssignTask",
    {"user_id": fields.String(required=True, example="uuid-of-user")},
)


def _current_user():
    user_id = get_jwt_identity()
    user = auth_service.get_user_by_id(user_id)
    if not user:
        tasks_ns.abort(401, "User not found")
    return user


@tasks_ns.route("")
class TaskList(Resource):
    @jwt_required()
    @tasks_ns.response(200, "List of tasks")
    def get(self):
        user = _current_user()
        page = request.args.get("page", 1, type=int)
        per_page = min(request.args.get("per_page", 20, type=int), 100)
        status = request.args.get("status")
        critical_level = request.args.get("critical_level")
        filter_type = request.args.get("filter", "all")

        try:
            pagination = task_service.get_tasks(
                user, page, per_page, status, critical_level, filter_type
            )
        except ValueError as e:
            tasks_ns.abort(400, str(e))

        return {
            "tasks": [t.to_dict() for t in pagination.items],
            "total": pagination.total,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "pages": pagination.pages,
        }, 200

    @jwt_required()
    @tasks_ns.expect(task_model)
    @tasks_ns.response(201, "Task created")
    @tasks_ns.response(400, "Validation error")
    def post(self):
        from app.api.v1.tasks.schemas import CreateTaskSchema

        user = _current_user()

        try:
            data = CreateTaskSchema(**request.json)
        except ValidationError as e:
            tasks_ns.abort(400, str(e))

        try:
            task = task_service.create_task(user, data.model_dump())
        except ValueError as e:
            tasks_ns.abort(400, str(e))

        return task.to_dict(), 201


@tasks_ns.route("/<string:task_id>")
class TaskDetail(Resource):
    @jwt_required()
    @tasks_ns.response(200, "Task details")
    @tasks_ns.response(404, "Task not found")
    def get(self, task_id: str):
        user = _current_user()

        try:
            task = task_service.get_task(task_id, user)
        except LookupError as e:
            tasks_ns.abort(404, str(e))
        except PermissionError as e:
            tasks_ns.abort(403, str(e))

        return task.to_dict(), 200

    @jwt_required()
    @tasks_ns.expect(update_task_model)
    @tasks_ns.response(200, "Task updated")
    @tasks_ns.response(403, "Forbidden")
    @tasks_ns.response(404, "Task not found")
    def put(self, task_id: str):
        from app.api.v1.tasks.schemas import UpdateTaskSchema

        user = _current_user()

        try:
            data = UpdateTaskSchema(**request.json)
        except ValidationError as e:
            tasks_ns.abort(400, str(e))

        try:
            task = task_service.update_task(task_id, user, data.model_dump(exclude_none=True))
        except LookupError as e:
            tasks_ns.abort(404, str(e))
        except PermissionError as e:
            tasks_ns.abort(403, str(e))

        return task.to_dict(), 200

    @jwt_required()
    @tasks_ns.response(204, "Task deleted")
    @tasks_ns.response(403, "Forbidden")
    @tasks_ns.response(404, "Task not found")
    def delete(self, task_id: str):
        user = _current_user()

        try:
            task_service.delete_task(task_id, user)
        except LookupError as e:
            tasks_ns.abort(404, str(e))
        except PermissionError as e:
            tasks_ns.abort(403, str(e))

        return "", 204


@tasks_ns.route("/<string:task_id>/assign")
class AssignTask(Resource):
    @jwt_required()
    @tasks_ns.expect(assign_model)
    @tasks_ns.response(200, "Task assigned")
    @tasks_ns.response(403, "Admins only")
    @tasks_ns.response(404, "Task or user not found")
    def post(self, task_id: str):
        from app.api.v1.tasks.schemas import AssignTaskSchema

        user = _current_user()

        try:
            data = AssignTaskSchema(**request.json)
        except ValidationError as e:
            tasks_ns.abort(400, str(e))

        try:
            task = task_service.assign_task(task_id, user, str(data.user_id))
        except PermissionError as e:
            tasks_ns.abort(403, str(e))
        except LookupError as e:
            tasks_ns.abort(404, str(e))

        return task.to_dict(), 200


@tasks_ns.route("/<string:task_id>/pickup")
class PickupTask(Resource):
    @jwt_required()
    @tasks_ns.response(200, "Task picked up")
    @tasks_ns.response(400, "Task already assigned")
    @tasks_ns.response(404, "Task not found")
    def post(self, task_id: str):
        user = _current_user()

        try:
            task = task_service.pickup_task(task_id, user)
        except LookupError as e:
            tasks_ns.abort(404, str(e))
        except ValueError as e:
            tasks_ns.abort(400, str(e))

        return task.to_dict(), 200
