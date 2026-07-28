from flask import Blueprint, jsonify, request
from sqlalchemy import desc

from src.database import db
from src.models import Account, Transaction

transactions_bp = Blueprint("transactions", __name__, url_prefix="/api/accounts")

@transactions_bp.route("/<string:requested_id>/transactions", methods=["GET"])
def get_account_transactions(requested_id: str):

    account = Account.query.filter_by(account_id=requested_id).first_or_404()

    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    mcc = request.args.get("mcc")

    limit = int(request.args.get("limit", 50))
    offset = int(request.args.get("offset", 0))

    query = Transaction.query.filter(Transaction.account_id == account.id)

    if date_from:
        query = query.filter(Transaction.transaction_time >= date_from)

    if date_to:
        query = query.filter(Transaction.transaction_time <= date_to)

    if mcc:
        query = query.filter(Transaction.mcc == int(mcc))

    transactions = (
        query.order_by(desc(Transaction.transaction_time))
        .limit(limit)
        .offset(offset)
        .all()
    )

    result = []
    for tx in transactions:
        result.append({
            "id": tx.id,
            "transaction_id": tx.transaction_id,
            "amount": tx.amount,
            "description": tx.description,
            "mcc": tx.mcc,
            "transaction_time": tx.transaction_time.isoformat() if tx.transaction_time else None,
        })

    return jsonify({
        "account_id": account.account_id,
        "limit": limit,
        "offset": offset,
        "transactions": result,
    }), 200