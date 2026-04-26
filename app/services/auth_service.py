import hashlib
import secrets
from datetime import datetime, timedelta

import bcrypt
import structlog
from flask_jwt_extended import create_access_token, create_refresh_token

from app.extensions import db
from app.models.user import User
from app.services.email_service import send_reset_email

logger = structlog.get_logger()


def register(email: str, name: str, password: str) -> User:
    if User.query.filter_by(email=email).first():
        raise ValueError("Email already registered")

    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    user = User(email=email, name=name, password_hash=password_hash)
    db.session.add(user)
    db.session.commit()

    logger.info("User registered", user_id=str(user.id), email=email)
    return user


def login(email: str, password: str) -> tuple[str, str]:
    user = User.query.filter_by(email=email, is_active=True).first()

    if not user or not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
        raise ValueError("Invalid credentials")

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    logger.info("User logged in", user_id=str(user.id))
    return access_token, refresh_token


def refresh_access_token(user_id: str) -> str:
    return create_access_token(identity=user_id)


def forgot_password(email: str) -> None:
    user = User.query.filter_by(email=email, is_active=True).first()
    if not user:
        # Do not reveal whether the email exists
        return

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    user.reset_token = token_hash
    user.reset_token_expires = datetime.utcnow() + timedelta(hours=1)
    db.session.commit()

    send_reset_email(user.email, raw_token)
    logger.info("Password reset requested", user_id=str(user.id))


def reset_password(token: str, new_password: str) -> User:
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    user = User.query.filter_by(reset_token=token_hash).first()

    if not user or not user.reset_token_expires:
        raise ValueError("Invalid or expired reset token")

    if user.reset_token_expires < datetime.utcnow():
        raise ValueError("Invalid or expired reset token")

    user.password_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
    user.reset_token = None
    user.reset_token_expires = None
    db.session.commit()

    logger.info("Password reset successful", user_id=str(user.id))
    return user


def get_user_by_id(user_id: str) -> User | None:
    return User.query.filter_by(id=user_id, is_active=True).first()
