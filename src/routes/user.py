from flask import Blueprint, jsonify, request


users_bp = Blueprint("users", __name__, url_prefix="/api/users")


@users_bp.route("", methods=["POST"])
def create_user():
    pass
    # TODO: 4. Implement endpoint

    # 1. Create user using SQLAlchemy (you can create separate function in services directory)
    # user = User(username=username, email=email)
    # db.session.add(user)
    # db.session.commit()

    # 2. Fetch monobank vypyska for may
    # for transaction in transactions:
    #     transaction = Transaction(mcc=transcation["mcc"], ....)
    #     db.session.add(transaction)
    #     db.session.commit()

    # return ...
