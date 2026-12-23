"""Validate production settings without importing app or initializing its database."""
import os
from pathlib import Path
from flask import Flask
from security_config import configure_security


def check():
    if os.environ.get("LAWCOURT_ENV") != "production":
        raise RuntimeError("LAWCOURT_ENV must be production.")
    app = Flask(__name__)
    app.config.update(
        ACCOUNT_DB=Path(os.environ.get("LAWCOURT_ACCOUNT_DB", "")),
        ACCOUNT_LINK_ORIGIN=os.environ.get("LAWCOURT_BASE_URL", ""),
    )
    configure_security(app)
    return {
        "production_settings_and_database": True,
        "mail_credentials_present": bool(os.environ.get("LAWCOURT_GMAIL_ADDRESS") and os.environ.get("LAWCOURT_GMAIL_APP_PASSWORD")),
        "google_credentials_present": bool(os.environ.get("LAWCOURT_GOOGLE_CLIENT_ID") and os.environ.get("LAWCOURT_GOOGLE_CLIENT_SECRET")),
        "external_delivery_and_https_verified": False,
    }


if __name__ == "__main__":
    import json
    try:
        result = check()
    except (RuntimeError, ValueError):
        raise SystemExit("Production check failed. Review required settings; no DB was initialized.")
    print(json.dumps(result))
