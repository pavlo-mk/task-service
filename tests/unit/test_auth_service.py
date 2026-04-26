import hashlib
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import bcrypt
import pytest

from app.models.user import User


@pytest.fixture
def mock_user():
    user = MagicMock(spec=User)
    user.id = "test-user-id"
    user.email = "test@example.com"
    user.name = "Test User"
    user.is_active = True
    user.password_hash = bcrypt.hashpw(b"password123", bcrypt.gensalt()).decode()
    user.reset_token = None
    user.reset_token_expires = None
    return user


class TestRegister:
    def test_register_success(self, app):
        with app.app_context():
            with (
                patch("app.services.auth_service.User") as MockUser,
                patch("app.services.auth_service.db") as mock_db,
            ):
                MockUser.query.filter_by.return_value.first.return_value = None
                mock_instance = MagicMock()
                mock_instance.id = "new-user-id"
                mock_instance.email = "new@example.com"
                MockUser.return_value = mock_instance

                from app.services.auth_service import register

                user = register("new@example.com", "New User", "password123")

                mock_db.session.add.assert_called_once()
                mock_db.session.commit.assert_called_once()
                assert user.email == "new@example.com"

    def test_register_duplicate_email(self, app):
        with app.app_context():
            with patch("app.services.auth_service.User") as MockUser:
                MockUser.query.filter_by.return_value.first.return_value = MagicMock()

                from app.services.auth_service import register

                with pytest.raises(ValueError, match="Email already registered"):
                    register("existing@example.com", "User", "password123")


class TestLogin:
    def test_login_success(self, app, mock_user):
        with app.app_context():
            with (
                patch("app.services.auth_service.User") as MockUser,
                patch("app.services.auth_service.create_access_token") as mock_access,
                patch("app.services.auth_service.create_refresh_token") as mock_refresh,
            ):
                MockUser.query.filter_by.return_value.first.return_value = mock_user
                mock_access.return_value = "access_token"
                mock_refresh.return_value = "refresh_token"

                from app.services.auth_service import login

                access, refresh = login("test@example.com", "password123")

                assert access == "access_token"
                assert refresh == "refresh_token"

    def test_login_wrong_password(self, app, mock_user):
        with app.app_context():
            with patch("app.services.auth_service.User") as MockUser:
                MockUser.query.filter_by.return_value.first.return_value = mock_user

                from app.services.auth_service import login

                with pytest.raises(ValueError, match="Invalid credentials"):
                    login("test@example.com", "wrongpassword")

    def test_login_user_not_found(self, app):
        with app.app_context():
            with patch("app.services.auth_service.User") as MockUser:
                MockUser.query.filter_by.return_value.first.return_value = None

                from app.services.auth_service import login

                with pytest.raises(ValueError, match="Invalid credentials"):
                    login("nobody@example.com", "password123")


class TestForgotPassword:
    def test_forgot_password_existing_user(self, app, mock_user):
        with app.app_context():
            with (
                patch("app.services.auth_service.User") as MockUser,
                patch("app.services.auth_service.db") as mock_db,
                patch("app.services.auth_service.send_reset_email") as mock_email,
            ):
                MockUser.query.filter_by.return_value.first.return_value = mock_user

                from app.services.auth_service import forgot_password

                forgot_password("test@example.com")

                mock_db.session.commit.assert_called_once()
                mock_email.assert_called_once()
                assert mock_user.reset_token is not None

    def test_forgot_password_unknown_email(self, app):
        with app.app_context():
            with (
                patch("app.services.auth_service.User") as MockUser,
                patch("app.services.auth_service.send_reset_email") as mock_email,
            ):
                MockUser.query.filter_by.return_value.first.return_value = None

                from app.services.auth_service import forgot_password

                # Should not raise, should not send email
                forgot_password("nobody@example.com")
                mock_email.assert_not_called()


class TestResetPassword:
    def test_reset_password_success(self, app, mock_user):
        with app.app_context():
            raw_token = "valid-raw-token"
            token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
            mock_user.reset_token = token_hash
            mock_user.reset_token_expires = datetime.utcnow() + timedelta(hours=1)

            with (
                patch("app.services.auth_service.User") as MockUser,
                patch("app.services.auth_service.db") as mock_db,
            ):
                MockUser.query.filter_by.return_value.first.return_value = mock_user

                from app.services.auth_service import reset_password

                user = reset_password(raw_token, "newpassword123")

                mock_db.session.commit.assert_called_once()
                assert mock_user.reset_token is None
                assert mock_user.reset_token_expires is None

    def test_reset_password_expired_token(self, app, mock_user):
        with app.app_context():
            raw_token = "expired-token"
            token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
            mock_user.reset_token = token_hash
            mock_user.reset_token_expires = datetime.utcnow() - timedelta(hours=2)

            with patch("app.services.auth_service.User") as MockUser:
                MockUser.query.filter_by.return_value.first.return_value = mock_user

                from app.services.auth_service import reset_password

                with pytest.raises(ValueError, match="Invalid or expired reset token"):
                    reset_password(raw_token, "newpassword123")

    def test_reset_password_invalid_token(self, app):
        with app.app_context():
            with patch("app.services.auth_service.User") as MockUser:
                MockUser.query.filter_by.return_value.first.return_value = None

                from app.services.auth_service import reset_password

                with pytest.raises(ValueError, match="Invalid or expired reset token"):
                    reset_password("bad-token", "newpassword123")
