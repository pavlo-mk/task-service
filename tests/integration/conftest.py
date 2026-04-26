from unittest.mock import patch

import pytest

from app.extensions import db
from app.models.user import User, UserRole
from app.services.auth_service import register


@pytest.fixture
def regular_user(app, db):
    with app.app_context():
        with patch("app.services.auth_service.send_reset_email"):
            user = register("user@example.com", "Regular User", "password123")
    return user


@pytest.fixture
def admin_user(app, db):
    with app.app_context():
        with patch("app.services.auth_service.send_reset_email"):
            user = register("admin@example.com", "Admin User", "password123")
            user.role = UserRole.ADMIN
            db.session.commit()
    return user


@pytest.fixture
def user_token(client, regular_user):
    with patch("app.services.kafka_producer.produce"):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "password123"},
        )
    return response.json["access_token"]


@pytest.fixture
def admin_token(client, admin_user):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "password123"},
    )
    return response.json["access_token"]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
