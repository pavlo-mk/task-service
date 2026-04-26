from datetime import timedelta

import structlog
from flask import Flask, jsonify
from flask_restx import Api

from app.config import settings
from app.extensions import db, jwt, limiter, migrate

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.add_log_level,
        structlog.processors.JSONRenderer(),
    ]
)

logger = structlog.get_logger()


def create_app(test_config=None):
    app = Flask(__name__)

    app.config["SECRET_KEY"] = settings.SECRET_KEY
    app.config["DEBUG"] = settings.DEBUG
    app.config["TESTING"] = settings.TESTING
    app.config["SQLALCHEMY_DATABASE_URI"] = settings.SQLALCHEMY_DATABASE_URI
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = settings.SQLALCHEMY_TRACK_MODIFICATIONS
    app.config["JWT_SECRET_KEY"] = settings.JWT_SECRET_KEY
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(
        seconds=settings.JWT_ACCESS_TOKEN_EXPIRES_SECONDS
    )
    app.config["JWT_REFRESH_TOKEN_EXPIRES"] = timedelta(
        seconds=settings.JWT_REFRESH_TOKEN_EXPIRES_SECONDS
    )

    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)
    migrate.init_app(app, db)

    api = Api(
        app,
        version="1.0",
        title="Task Service API",
        description="Task management service with JWT auth",
        doc="/docs",
        prefix="/api/v1",
        authorizations={
            "Bearer": {
                "type": "apiKey",
                "in": "header",
                "name": "Authorization",
                "description": "Type: Bearer <your_token>",
            }
        },
        security="Bearer",
    )

    from app.api.v1.health import health_ns
    from app.api.v1.auth.routes import auth_ns
    from app.api.v1.tasks.routes import tasks_ns

    api.add_namespace(health_ns)
    api.add_namespace(auth_ns)
    api.add_namespace(tasks_ns)

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({"message": "Token has expired"}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        return jsonify({"message": "Invalid token"}), 401

    @jwt.unauthorized_loader
    def missing_token_callback(error):
        return jsonify({"message": "Authorization token is required"}), 401

    return app
