from unittest.mock import patch

import pytest


class TestRegister:
    def test_register_success(self, client):
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "new@example.com", "name": "New User", "password": "password123"},
        )
        assert response.status_code == 201
        data = response.json
        assert data["email"] == "new@example.com"
        assert data["name"] == "New User"
        assert "id" in data
        assert "password_hash" not in data

    def test_register_duplicate_email(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "dup@example.com", "name": "User", "password": "password123"},
        )
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "dup@example.com", "name": "User", "password": "password123"},
        )
        assert response.status_code == 400

    def test_register_invalid_email(self, client):
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email", "name": "User", "password": "password123"},
        )
        assert response.status_code == 400

    def test_register_short_password(self, client):
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "name": "User", "password": "short"},
        )
        assert response.status_code == 400


class TestLogin:
    def test_login_success(self, client, regular_user):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "password123"},
        )
        assert response.status_code == 200
        data = response.json
        assert "access_token" in data
        assert "refresh_token" in data

    def test_login_wrong_password(self, client, regular_user):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401

    def test_login_unknown_email(self, client):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "password123"},
        )
        assert response.status_code == 401


class TestRefresh:
    def test_refresh_success(self, client, regular_user):
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "password123"},
        )
        refresh_token = login_response.json["refresh_token"]

        response = client.post(
            "/api/v1/auth/refresh",
            headers={"Authorization": f"Bearer {refresh_token}"},
        )
        assert response.status_code == 200
        assert "access_token" in response.json


class TestForgotPassword:
    def test_forgot_password_always_returns_200(self, client):
        with patch("app.services.auth_service.send_reset_email"):
            response = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "anyone@example.com"},
            )
        assert response.status_code == 200

    def test_forgot_password_sends_email_for_existing_user(self, client, regular_user):
        with patch("app.services.auth_service.send_reset_email") as mock_email:
            client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "user@example.com"},
            )
        mock_email.assert_called_once()


class TestResetPassword:
    def test_reset_password_success(self, client, app, regular_user, db):
        import hashlib
        import secrets
        from datetime import datetime, timedelta

        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

        with app.app_context():
            from app.models.user import User as UserModel

            user = UserModel.query.filter_by(email="user@example.com").first()
            user.reset_token = token_hash
            user.reset_token_expires = datetime.utcnow() + timedelta(hours=1)
            db.session.commit()

        response = client.post(
            f"/api/v1/auth/reset-password/{raw_token}",
            json={"password": "newpassword123"},
        )
        assert response.status_code == 200

    def test_reset_password_invalid_token(self, client):
        response = client.post(
            "/api/v1/auth/reset-password/invalid-token",
            json={"password": "newpassword123"},
        )
        assert response.status_code == 400
