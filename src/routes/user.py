from flask import Blueprint, jsonify, request
from src.database import db
from src.models import User, Transaction
from src.services.monobank import fetch_statement


users_bp = Blueprint("users", __name__, url_prefix="/api/users")

@users_bp.route("", methods=["POST"])

def create_user():
    # 1. Create user using SQLAlchemy (you can create separate function in services directory)
    data = request.get_json()
    email = data.get("email")
    token = data.get("mono_token")

    # TODO: 2 - retrieve client-info /personal/client-info (https://api.monobank.ua/docs/index.html#tag/Kliyentski-personalni-dani/paths/~1personal~1client-info/get)
    # TODO: 3 - store fetched information in User table
    user = User(email=email, mono_token=token, ...)
    db.session.add(user)
    db.session.flush()

    # TODO: 4 - store all jar from client-info response
    # for jar in jars:
    #     jar = Jar(....)
    #     db.session.add(jar)
    # db.session.commit()

    # TODO: 5 - store all account from client-info response
    # for account in accounts:
    #     account = Account(....)
    #     db.session.add(account)
    # db.session.commit()

    # TODO: 6 - store all transaction for each account
    for account in accounts:
        # account_id = account['id']  # дефолтна картка
        transactions_data = fetch_statement(token, account_id)
        for tx in transactions_data:
            transaction = Transaction(

            )
            db.session.add(transaction)

    db.session.commit()
    return jsonify({"status": "success", "user_id": user.id}), 201 #це спеціальна функція Flask. Вона бере звичайний Python-словник {"status": "success", ...} і перетворює його на текстовий формат JSON
