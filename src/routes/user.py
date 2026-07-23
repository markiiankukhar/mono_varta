from flask import Blueprint, jsonify, request
from src.database import db
from src.models import User, Transaction, Jar, Account
from src.services.monobank import fetch_statement
from src.services.monobank import fetch_client_info
from datetime import datetime, timezone

users_bp = Blueprint("users", __name__, url_prefix="/api/users")

@users_bp.route("", methods=["POST"])
def create_user():
    # 1. Create user using SQLAlchemy (you can create separate function in services directory)
    data = request.get_json()
    email = data.get("email")
    token = data.get("mono_token")

    # TODO: 2 - retrieve client-info /personal/client-info (https://api.monobank.ua/docs/index.html#tag/Kliyentski-personalni-dani/paths/~1personal~1client-info/get)
    client_data = fetch_client_info(token)
    client_id = client_data.get("clientId")
    mono_name = client_data.get("name", "")

    name_parts = mono_name.split(" ")
    if len(name_parts) == 2:
        first_name = name_parts[0]
        last_name = name_parts[1]
    else:
        first_name = ""
        last_name = ""

    # TODO: 3 - store fetched information in User table
    user = User(
        email=email,
        monobank_token=token,
        client_id=client_id,
        first_name=first_name,
        last_name=last_name
    )
    db.session.add(user)
    db.session.flush()

    # TODO: 4 - store all jar from client-info response
    # for jar in jars:
    #     jar = Jar(....)
    #     db.session.add(jar)
    # db.session.commit()
    jars = client_data.get("jars", [])
    for jar_data in jars:
        jar = Jar(
            jar_id=jar_data.get("id"),
            user_id=user.id,
            title=jar_data.get("title"),
            description=jar_data.get("description"),
            currency_code=jar_data.get("currencyCode"),
            balance=jar_data.get("balance", 0),
            goal=jar_data.get("goal", 0)
        )
        db.session.add(jar)
    db.session.commit()

    # TODO: 5 - store all account from client-info response
    # for account in accounts:
    #     account = Account(....)
    #     db.session.add(account)
    # db.session.commit()
    accounts = client_data.get("accounts", [])
    for account_data in accounts:
        account = Account(
            account_id=account_data.get("id"),
            user_id=user.id,
            currency_code=account_data.get("currencyCode"),
            balance=account_data.get("balance", 0),
            credit_limit=account_data.get("creditLimit", 0),
            type=account_data.get("type"),
            iban=account_data.get("iban")
        )
        db.session.add(account)
    db.session.commit()

    print(accounts)
    # TODO: 6 - store all transaction for each account
    # Отримуємо об'єкти створених акаунтів з нашої БД, щоб мати доступ до db_account.id
    db_accounts = Account.query.filter_by(user_id=user.id).all()

    for db_account in db_accounts:
        # Для запиту в Monobank використовуємо монобанкувський account_id
        transactions_data = fetch_statement(token, db_account.account_id)

        for tx in transactions_data:
            raw_time = tx.get("time")
            tx_time = datetime.fromtimestamp(raw_time, tz=timezone.utc) if raw_time else None

            transaction = Transaction(
                # Зв'язуємо з первинним ключем нашої таблиці accounts:
                account_id=db_account.id,

                transaction_id=tx.get("id"),
                transaction_time=tx_time,
                description=tx.get("description"),
                amount=tx.get("amount"),
                currency_code=tx.get("currencyCode"),
                balance=tx.get("balance"),
                mcc=tx.get("mcc"),
                # Заповнюємо інші поля за наявностІ
                original_amount=tx.get("originalAmount"),
                hold=tx.get("hold", False),
                comment=tx.get("comment"),
                receipt_id=tx.get("receiptId"),
                invoice_id=tx.get("invoiceId"),
                counter_edrpou=tx.get("counterEdrpou"),
                counter_iban=tx.get("counterIban"),
                counter_name=tx.get("counterName")
            )
            db.session.add(transaction)

    db.session.commit()
    return jsonify({"status": "success", "user_id": user.id}), 201 #це спеціальна функція Flask. Вона бере звичайний Python-словник {"status": "success", ...} і перетворює його на текстовий формат JSON


# @users_bp.route("/<id:int>", methods=["GET"])
# def get_user(id):
#     """
#     TODO: return user info + jars + accounts
#     {
#         "first_name: "fsdfad",
#         "email: "fsdfad",
#         "last_name: "fsdfad",
#         "accounts": [{....}],
#         "jars": [{...}],
#     """
#
#
# @users_bp.route("/<id:int>", methods=["PATCH"])
# def get_user(id):
#     """
#     TODO: update user first name, last name, email
#     """
#
#
# @users_bp.route("/<id:int>", methods=["DELETE"])
# def delete_user(id):
#     """
#     TODO: delete users with cascade
#     /api/users/12341234
#     """