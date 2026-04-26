from uuid import UUID

from pydantic import BaseModel, Field

from app.models.task import CriticalLevel, TaskStatus


class CreateTaskSchema(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    critical_level: CriticalLevel = CriticalLevel.LOW
    assigned_to_id: UUID | None = None


class UpdateTaskSchema(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    critical_level: CriticalLevel | None = None
    status: TaskStatus | None = None


class AssignTaskSchema(BaseModel):
    user_id: UUID
