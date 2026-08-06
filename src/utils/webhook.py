"""Webhook utilities for callback URL formatting."""

from urllib.parse import urljoin


def get_callback_url(app, endpoint: str = "/api/webhooks/monobank-transactions") -> str:
    """
    Get the complete webhook callback URL from Flask app config.
    
    Args:
        app: Flask application instance
        endpoint: Webhook endpoint path (default: "/api/webhooks/transactions")
    
    Returns:
        Complete callback URL (e.g., "https://abc123.ngrok.io/api/webhooks/transactions")
    
    Raises:
        ValueError: If WEBHOOK_HOST not configured
    
    Examples:
        get_callback_url(app)
        → "https://abc123.ngrok.io/api/webhooks/transactions"
        
        get_callback_url(app, "/webhooks/tx")
        → "https://abc123.ngrok.io/webhooks/tx"
    """
    webhook_host = app.config.get("WEBHOOK_HOST")
    
    if not webhook_host:
        raise ValueError(
            "WEBHOOK_HOST not configured. Set it in .env:\n"
            "  WEBHOOK_HOST=http://localhost:5000 (dev)\n"
            "  WEBHOOK_HOST=https://ngrok.io (staging)\n"
            "  WEBHOOK_HOST=https://api.example.com (prod)"
        )
    
    # Ensure endpoint starts with /
    if not endpoint.startswith("/"):
        endpoint = "/" + endpoint
    
    return urljoin(webhook_host, endpoint)
