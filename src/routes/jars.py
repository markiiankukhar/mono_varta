from flask import Blueprint, jsonify
from src.database import db
from src.models import Jar, User

jars_bp = Blueprint("jars", __name__, url_prefix="/api/jars")

@jars_bp.route("/<string:requested_id>", methods=["GET"])
def get_jar_details(requested_id: str):

    jar = Jar.query.filter_by(jar_id=requested_id).first_or_404(
        description="Jar not found"
    )

    user = User.query.get(jar.user_id)

    balance = jar.balance or 0
    goal = jar.goal or 0

    progress_percent = round((balance / goal) * 100, 2) if goal > 0 else 0.0
    left_to_gather = max(0, goal - balance) if goal > 0 else 0
    is_completed = (balance >= goal) if goal > 0 else False

    return jsonify({
        "jar": {
            "id": jar.id,
            "jar_id": jar.jar_id,
            "title": jar.title,
            "description": jar.description,
            "currency_code": jar.currency_code,
            "balance": balance,
            "goal": goal,
            "progress_percent": progress_percent,
            "left_to_gather": left_to_gather,
            "is_completed": is_completed,
            "owner": {
                "user_id": user.id if user else None,
                "first_name": user.first_name if user else None,
                "last_name": user.last_name if user else None,
                "full_name": f"{user.first_name} {user.last_name}" if user else None,
            },
            "created_at": jar.created_at.isoformat() if jar.created_at else None,
        }
    }), 200