from flask import Blueprint, jsonify
from src.database import db
from src.models import Transaction, Account
from sqlalchemy import func

account_bp = Blueprint("accounts", __name__, url_prefix="/api/accounts")

@account_bp.route("/<string:requested_id>", methods=["GET"])
def get_account_details(requested_id: str):

    account = Account.query.filter_by(account_id=requested_id).first_or_404(description="Account not found")


    stats = db.session.query(
        func.count(Transaction.id).label("transactions_count"),
        func.max(Transaction.transaction_time).label("last_transaction_time")
    ).filter(Transaction.account_id == account.id).first()

    last_tx_time = (
        stats.last_transaction_time.isoformat()# .isoformat() перетворює дату у стандартний рядок формату ISO 8601
    )


    return jsonify({
        "account": {
            "id": account.id,
            "account_id": account.account_id,
            "user_id": account.user_id,
            "currency_code": account.currency_code,
            "balance": account.balance,
            "credit_limit": account.credit_limit,
            "type": account.type,
            "iban": account.iban,
            "transactions_count": stats.transactions_count if stats else 0,
            "last_transaction_time": last_tx_time
        }
    }), 200