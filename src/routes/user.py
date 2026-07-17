from flask import Blueprint, jsonify, request
from src.database import db
from src.models import User, Transaction
from src.services.monobank import fetch_statement


users_bp = Blueprint("users", __name__, url_prefix="/api/users")

@users_bp.route("", methods=["POST"])

def create_user():
    # TODO: 4. Implement endpoint
    # 1. Create user using SQLAlchemy (you can create separate function in services directory)
    data = request.get_json()
    email = data.get("email")
    token = data.get("mono_token")
    account_id = "0"  # дефолтна картка


    user = User(email=email, mono_token=token)
    db.session.add(user)
    db.session.flush()

    # 2. Fetch monobank vypyska for may
    # for transaction in transactions:
    #     transaction = Transaction(mcc=transcation["mcc"], ....)
    #     db.session.add(transaction)
    #     db.session.commit()
    transactions_data = fetch_statement(token, account_id)
    for tx in transactions_data:
        transaction = Transaction(
            transaction_id=tx.get("id"),
            user_id=user.id,
            mcc=tx.get("mcc"),
            description=tx.get("description", ""),
            amount=tx.get("amount"),
            operation_amount=tx.get("operationAmount"),
            currency_code=tx.get("currencyCode"),
            op_time=tx.get("time")
        )
        db.session.add(transaction)
    db.session.commit()
    return jsonify({"status": "success", "user_id": user.id}), 201 #це спеціальна функція Flask. Вона бере звичайний Python-словник {"status": "success", ...} і перетворює його на текстовий формат JSON
