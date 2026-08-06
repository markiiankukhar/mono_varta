from http import HTTPStatus

from flask import Blueprint, request
from sqlalchemy import desc

from src.models import Account, Transaction
from src.utils.responses import error_response, handle_errors, success_response

transactions_bp = Blueprint("transactions", __name__, url_prefix="/api/accounts")


@transactions_bp.route("/<string:requested_id>/transactions", methods=["GET"])
@handle_errors
def get_account_transactions(requested_id: str):
    account = Account.query.filter_by(account_id=requested_id).first()

    if not account:
        return error_response(
            message="Account not found",
            code="NOT_FOUND",
            status_code=HTTPStatus.NOT_FOUND,
        )

    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    mcc = request.args.get("mcc")

    raw_limit = int(request.args.get("limit", 50))
    limit = max(1, min(raw_limit, 100))
    offset = max(0, int(request.args.get("offset", 0)))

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

    data = {
        "account_id": account.account_id,
        "limit": limit,
        "offset": offset,
        "transactions": [
            {
                "id": tx.id,
                "transaction_id": tx.transaction_id,
                "amount": tx.amount,
                "description": tx.description,
                "mcc": tx.mcc,
                "transaction_time": (
                    tx.transaction_time.isoformat()
                    if tx.transaction_time
                    else None
                ),
            }
            for tx in transactions
        ],
    }

    return success_response(data=data, status_code=HTTPStatus.OK)
