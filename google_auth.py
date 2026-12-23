"""Google OpenID Connect and first-login design selection."""

import os
import time

from authlib.integrations.base_client import OAuthError
from authlib.integrations.flask_client import OAuth
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from joserfc.errors import JoseError
from requests.exceptions import RequestException

import account_store as accounts
from auth import DESIGNS, attempt, finish_login, form_error

google_auth = Blueprint("google_auth", __name__)
oauth = OAuth()
PROVIDER_ERRORS = (OAuthError, JoseError, RequestException, ValueError, KeyError)


def configure_google(app):
    app.register_blueprint(google_auth)
    client_id = os.environ.get("LAWCOURT_GOOGLE_CLIENT_ID")
    secret = os.environ.get("LAWCOURT_GOOGLE_CLIENT_SECRET")
    app.config["GOOGLE_SIGN_IN"] = bool(client_id and secret)
    oauth.init_app(app)
    if client_id and secret:
        oauth.register(
            "google",
            client_id=client_id,
            client_secret=secret,
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email", "code_challenge_method": "S256"},
        )


def return_to_login(message):
    flash(message)
    return redirect(url_for("auth.login"), code=303)


def provider_failure(error):
    current_app.logger.warning("Google sign-in stopped (%s).", type(error).__name__)
    return return_to_login("Google 로그인을 완료하지 못했습니다. 다시 시도해 주세요.")


@google_auth.post("/auth/google")
def start():
    if not current_app.config["GOOGLE_SIGN_IN"]:
        return return_to_login("Google 로그인 설정을 확인해 주세요.")
    if not attempt("google-start", 20):
        return return_to_login("로그인 시도가 많습니다. 잠시 후 다시 시도해 주세요.")

    session.pop("google_pending", None)
    callback = current_app.config["ACCOUNT_LINK_ORIGIN"] + url_for(".callback")
    try:
        return oauth.google.authorize_redirect(callback, prompt="select_account")
    except PROVIDER_ERRORS as error:
        return provider_failure(error)


@google_auth.get("/auth/google/callback")
def callback():
    if not current_app.config["GOOGLE_SIGN_IN"]:
        return return_to_login("Google 로그인 설정을 확인해 주세요.")
    if not attempt("google-callback", 30):
        return return_to_login("로그인 시도가 많습니다. 잠시 후 다시 시도해 주세요.")

    try:
        # Authlib consumes state, exchanges the PKCE code, and verifies the ID token and nonce.
        token = oauth.google.authorize_access_token(timeout=10)
        claims = token["userinfo"]
        subject = claims.get("sub")
        if not isinstance(subject, str) or not 1 <= len(subject) <= 255:
            raise ValueError("invalid subject")
    except PROVIDER_ERRORS as error:
        return provider_failure(error)

    account = accounts.google_account(subject)
    if account:
        return finish_login(account)
    session.clear()
    session["google_pending"] = {"subject": subject, "expires_at": int(time.time()) + 600}
    return redirect(url_for(".design"), code=303)


@google_auth.route("/auth/google/design", methods=["GET", "POST"])
def design():
    pending = session.get("google_pending")
    if not pending or pending["expires_at"] <= int(time.time()):
        session.pop("google_pending", None)
        return return_to_login("스타일을 선택하려면 Google 로그인을 다시 시작해 주세요.")

    template = "auth/google-design.html"
    if request.method == "GET":
        return render_template(template)

    selected = request.form.getlist("design")
    if len(selected) != 1 or selected[0] not in DESIGNS:
        return form_error(template, "법정 화면 스타일을 하나 선택해 주세요.")
    account = accounts.create_google_account(pending["subject"], selected[0])
    return finish_login(account)
