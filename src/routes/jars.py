from http import HTTPStatus
from flask import Blueprint

from src.models import Jar, User
from src.utils.responses import error_response, handle_errors, success_response

jars_bp = Blueprint("jars", __name__, url_prefix="/api/jars")


@jars_bp.route("/<string:requested_id>", methods=["GET"])
@handle_errors
def get_jar_details(requested_id: str):
    jar = Jar.query.filter_by(jar_id=requested_id).first()

    if not jar:
        return error_response(
            message="Jar not found",
            code="NOT_FOUND",
            status_code=HTTPStatus.NOT_FOUND,
        )

    # Якщо зв'язок db.relationship("User") є в моделі, можна навіть юзати jar.user
    user = User.query.get(jar.user_id)

    data = {
        "jar": {
            "id": jar.id,
            "jar_id": jar.jar_id,
            "title": jar.title,
            "description": jar.description,
            "currency_code": jar.currency_code,
            "balance": jar.balance or 0,
            "goal": jar.goal or 0,
            "progress_percent": jar.goal_progress_percent,
            "left_to_gather": jar.goal_leftover,
            "is_completed": jar.is_goal_completed,
            "owner": {
                "user_id": user.id if user else None,
                "first_name": user.first_name if user else None,
                "last_name": user.last_name if user else None,
                "full_name": f"{user.first_name} {user.last_name}" if user else None,
            },
            "created_at": jar.created_at.isoformat() if jar.created_at else None,
        }
    }

    return success_response(data=data, status_code=HTTPStatus.OK)