from flask import request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flask_restx import Namespace, Resource, fields
from pydantic import ValidationError

from app.extensions import limiter
from app.services import auth_service

auth_ns = Namespace("auth", description="Authentication", path="/auth")

register_model = auth_ns.model(
    "Register",
    {
        "email": fields.String(required=True, example="user@example.com"),
        "name": fields.String(required=True, example="John Doe"),
        "password": fields.String(required=True, example="password123"),
    },
)

login_model = auth_ns.model(
    "Login",
    {
        "email": fields.String(required=True, example="user@example.com"),
        "password": fields.String(required=True, example="password123"),
    },
)

forgot_password_model = auth_ns.model(
    "ForgotPassword",
    {"email": fields.String(required=True, example="user@example.com")},
)

reset_password_model = auth_ns.model(
    "ResetPassword",
    {"password": fields.String(required=True, example="newpassword123")},
)


@auth_ns.route("/register")
class Register(Resource):
    @auth_ns.expect(register_model)
    @auth_ns.response(201, "User created")
    @auth_ns.response(400, "Validation error or email already registered")
    @limiter.limit("10 per hour")
    def post(self):
        from app.api.v1.auth.schemas import RegisterSchema

        try:
            data = RegisterSchema(**request.json)
        except ValidationError as e:
            auth_ns.abort(400, str(e))

        try:
            user = auth_service.register(data.email, data.name, data.password)
        except ValueError as e:
            auth_ns.abort(400, str(e))

        return user.to_dict(), 201


@auth_ns.route("/login")
class Login(Resource):
    @auth_ns.expect(login_model)
    @auth_ns.response(200, "Login successful")
    @auth_ns.response(401, "Invalid credentials")
    @limiter.limit("20 per hour")
    def post(self):
        from app.api.v1.auth.schemas import LoginSchema

        try:
            data = LoginSchema(**request.json)
        except ValidationError as e:
            auth_ns.abort(400, str(e))

        try:
            access_token, refresh_token = auth_service.login(data.email, data.password)
        except ValueError:
            auth_ns.abort(401, "Invalid credentials")

        return {"access_token": access_token, "refresh_token": refresh_token}, 200


@auth_ns.route("/refresh")
class Refresh(Resource):
    @jwt_required(refresh=True)
    @auth_ns.response(200, "Token refreshed")
    def post(self):
        user_id = get_jwt_identity()
        access_token = auth_service.refresh_access_token(user_id)
        return {"access_token": access_token}, 200


@auth_ns.route("/logout")
class Logout(Resource):
    @jwt_required()
    @auth_ns.response(200, "Logged out")
    def post(self):
        return {"message": "Logged out successfully"}, 200


@auth_ns.route("/forgot-password")
class ForgotPassword(Resource):
    @auth_ns.expect(forgot_password_model)
    @auth_ns.response(200, "Reset email sent if account exists")
    @limiter.limit("5 per hour")
    def post(self):
        from app.api.v1.auth.schemas import ForgotPasswordSchema

        try:
            data = ForgotPasswordSchema(**request.json)
        except ValidationError as e:
            auth_ns.abort(400, str(e))

        auth_service.forgot_password(data.email)
        return {"message": "If this email is registered, a reset link has been sent"}, 200


@auth_ns.route("/reset-password/<string:token>")
class ResetPassword(Resource):
    @auth_ns.expect(reset_password_model)
    @auth_ns.response(200, "Password reset successful")
    @auth_ns.response(400, "Invalid or expired token")
    @limiter.limit("10 per hour")
    def post(self, token: str):
        from app.api.v1.auth.schemas import ResetPasswordSchema

        try:
            data = ResetPasswordSchema(**request.json)
        except ValidationError as e:
            auth_ns.abort(400, str(e))

        try:
            auth_service.reset_password(token, data.password)
        except ValueError as e:
            auth_ns.abort(400, str(e))

        return {"message": "Password reset successfully"}, 200
