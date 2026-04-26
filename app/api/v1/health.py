from flask_restx import Namespace, Resource

from app.extensions import db

health_ns = Namespace("health", description="Health check", path="/health")


@health_ns.route("")
class Health(Resource):
    def get(self):
        try:
            db.session.execute(db.text("SELECT 1"))
            db_status = "ok"
        except Exception:
            db_status = "error"

        status = "ok" if db_status == "ok" else "degraded"
        return {"status": status, "db": db_status}, 200 if status == "ok" else 503
