"""Account pages and local authentication."""

from functools import wraps
import hmac
import re
import secrets
import unicodedata

from flask import (
    Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import account_store as accounts
import mail_delivery

auth = Blueprint("auth", __name__)
SESSION_COOKIE = "court_login"
REMEMBER_COOKIE = "court_username"
SESSION_LIFETIME = 8 * 60 * 60
PASSWORD_METHOD = "scrypt:131072:8:1"
USERNAME = re.compile(r"[a-zA-Z0-9_]{4,20}")
EMAIL = re.compile(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+")
DESIGNS = {"male", "female"}
PASSWORD_RULES = "12자 이상 · 영문/숫자/특수문자 중 2종류 이상"


def valid_new_password(value):
    kinds = (bool(re.search(r"[A-Za-z]", value)), bool(re.search(r"[0-9]", value)),
             any(unicodedata.category(char)[0] in "PS" for char in value))
    return 12 <= len(value) <= 128 and sum(kinds) >= 2


UNKNOWN_PASSWORD_HASH = generate_password_hash(secrets.token_urlsafe(32), method=PASSWORD_METHOD)
MAIL_UNAVAILABLE = "현재 이메일을 보낼 수 없습니다. 잠시 후 다시 시도해 주세요."
TOKEN_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")
LINKS = {
    "verify": ("auth.verify_email", "[법정의 문] 이메일 인증", 24 * 60 * 60, "24시간"),
    "reset": ("auth.reset_password", "[법정의 문] 비밀번호 재설정", 30 * 60, "30분"),
}


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def configure_auth(app):
    app.register_blueprint(auth)
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["password_rules"] = PASSWORD_RULES

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            expected = session.get("csrf_token", "")
            supplied = request.form.get("csrf_token", "")
            if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
                abort(400, description="요청을 확인할 수 없습니다. 화면을 새로 열고 다시 시도해 주세요.")

    @app.after_request
    def account_headers(response):
        if request.blueprint in {"auth", "google_auth"}:
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response


def login_required(view):
    @wraps(view)
    def protected(*args, **kwargs):
        token = request.cookies.get(SESSION_COOKIE, "")
        g.login = accounts.active_session(token) if token and len(token) <= 64 else None
        if g.login is None:
            return redirect(url_for("auth.login"), code=303)
        return view(*args, **kwargs)
    return protected


def form_error(template, message, status=400, **fields):
    return render_template(template, error=message, **fields), status


def username_error(value, *, registration=False):
    if not value:
        return "아이디를 입력해 주세요."
    maximum = 7 if registration else 20
    if len(value) > maximum:
        return f"아이디는 최대 {maximum}자까지 입력할 수 있습니다."
    if len(value) < 4:
        return "아이디는 4자 이상 입력해 주세요."
    if not re.fullmatch(r"[A-Za-z0-9_]+", value):
        return "영문·숫자·밑줄만 사용할 수 있습니다."
    return ""


def email_error(value):
    if not value:
        return "이메일을 입력해 주세요."
    if len(value) > 254 or not EMAIL.fullmatch(value):
        return "이메일 주소 형식을 확인해 주세요."
    return ""


def password_errors(password, confirmation):
    errors = {}
    if not password:
        errors["password"] = "비밀번호를 입력해 주세요."
    elif len(password) > 128:
        errors["password"] = "비밀번호는 128자 이하로 입력해 주세요."
    elif not valid_new_password(password):
        errors["password"] = PASSWORD_RULES
    if not confirmation:
        errors["confirmation"] = "비밀번호 확인을 입력해 주세요."
    elif password != confirmation:
        errors["confirmation"] = "비밀번호가 일치하지 않습니다."
    return errors


def field_error_response(template, errors, status=400, **fields):
    return render_template(template, field_errors=errors, **fields), status


def cookie_options():
    return {"httponly": True, "samesite": "Lax", "secure": current_app.config.get("SESSION_COOKIE_SECURE",False) or request.is_secure}


def attempt(action, limit, username=None):
    ip = request.remote_addr or "local"
    allowed = accounts.allow_attempt(f"{action}:ip:{ip}", limit)
    if allowed and username:
        return accounts.allow_attempt(f"{action}:account:{username}", 8)
    return allowed


@auth.route("/login", methods=["GET", "POST"])
def login():
    template = "auth/login.html"
    remembered = request.cookies.get(REMEMBER_COOKIE, "")
    remembered = remembered if USERNAME.fullmatch(remembered) else ""
    if request.method == "GET":
        return render_template(template, username=remembered, remember=bool(remembered))

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    fields = {"username": username[:20], "remember": request.form.get("remember") == "1"}
    normalized = username.lower() if USERNAME.fullmatch(username) else None
    if not attempt("login", 25, normalized):
        return form_error(template, "로그인 시도가 많습니다. 잠시 후 다시 시도해 주세요.", 429, **fields)
    errors = {}
    if message := username_error(username):
        errors["username"] = message
    if not password:
        errors["password"] = "비밀번호를 입력해 주세요."
    elif len(password) > 128:
        errors["password"] = "비밀번호는 128자 이하로 입력해 주세요."
    if errors:
        return field_error_response(template, errors, **fields)
    account = accounts.account_for(normalized) if normalized else None
    if len(password) > 128 or not check_password_hash(
        account["password_hash"] if account else UNKNOWN_PASSWORD_HASH, password
    ) or account is None:
        return field_error_response(template, {"password": "아이디 또는 비밀번호를 다시 확인해 주세요."}, 401, **fields)

    return finish_login(account, remember=fields["remember"])


def finish_login(account, *, remember=None):
    old_token = request.cookies.get(SESSION_COOKIE, "")
    token = accounts.create_session(account["id"], account["password_hash"], old_token[:64], SESSION_LIFETIME)
    if token is None:
        flash("계정 정보가 변경되었습니다. 다시 로그인해 주세요.")
        return redirect(url_for("auth.login"), code=303)

    session.clear()
    response = redirect(url_for("cases.account_home"), code=303)
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_LIFETIME, **cookie_options())
    if remember is True:
        response.set_cookie(REMEMBER_COOKIE, account["username"], max_age=30 * 86400, **cookie_options())
    elif remember is False:
        response.delete_cookie(REMEMBER_COOKIE, **cookie_options())
    return response


@auth.route("/register", methods=["GET", "POST"])
def register():
    template = "auth/register.html"
    if request.method == "GET":
        return render_template(template)

    username = request.form.get("username", "")
    email = request.form.get("email", "").strip()
    design = request.form.get("design", "")
    password = request.form.get("password", "")
    fields = {"username": username[:20], "email": email[:254], "design": design}
    if not attempt("register", 10):
        return form_error(template, "가입 시도가 많습니다. 잠시 후 다시 시도해 주세요.", 429, **fields)
    errors = password_errors(password, request.form.get("confirmation", ""))
    if message := username_error(username, registration=True):
        errors["username"] = message
    if message := email_error(email):
        errors["email"] = message
    if design not in DESIGNS:
        errors["design"] = "성별을 선택해 주세요."
    if errors:
        return field_error_response(template, errors, **fields)
    if not accounts.create_account(username.lower(), generate_password_hash(password, method=PASSWORD_METHOD), email, design):
        return field_error_response(template, {"username": "이미 사용 중인 아이디입니다."}, 409, **fields)

    account = accounts.account_for(username.lower())
    mail_sent = send_link(account, "verify")
    response = finish_login(account)
    if mail_sent:
        flash("가입이 완료되었습니다. 받은 이메일을 열어 주소를 인증해 주세요.")
    else:
        flash("가입은 완료됐지만 인증 메일을 보내지 못했습니다. 로그인 화면에서 인증 메일을 다시 요청할 수 있습니다.")
    return response



@auth.post("/register/check-username")
def check_username():
    if not attempt("username-check", 40):
        return {"message": "확인 요청이 많습니다. 잠시 후 다시 시도해 주세요."}, 429
    username = request.form.get("username", "")
    if message := username_error(username, registration=True):
        return {"message": message}, 400
    available = accounts.account_for(username.lower()) is None
    return {"message": "사용 가능한 아이디입니다." if available else "이미 사용 중인 아이디입니다.",
            "available": available}



def send_link(account, purpose):
    endpoint, subject, lifetime, human_lifetime = LINKS[purpose]
    token = accounts.issue_link(account["id"], purpose, lifetime)
    link = current_app.config["ACCOUNT_LINK_ORIGIN"] + url_for(endpoint) + "#" + token
    body = f'{account["username"]} 님, 아래 링크를 {human_lifetime} 안에 열어 주세요.\n\n{link}\n\n본인이 요청하지 않았다면 이 메일을 무시하세요.'
    try:
        mail_delivery.send_account_link(account["email"], subject, body)
        return True
    except mail_delivery.MailDeliveryError:
        accounts.discard_link(token)
        current_app.logger.warning("Account mail delivery failed (%s).", purpose)
        return False


def request_link(purpose):
    template = "auth/forgot.html"
    fields = {"purpose": purpose}
    if request.method == "GET":
        return render_template(template, **fields)
    username = request.form.get("username", "").strip().lower()
    email = request.form.get("email", "").strip()
    fields.update(username=username[:20], email=email[:254])
    if not attempt(f"mail-{purpose}", 8, username if USERNAME.fullmatch(username) else None):
        return form_error(template, "요청이 많습니다. 잠시 후 다시 시도해 주세요.", 429, **fields)
    errors = {}
    if message := username_error(username):
        errors["username"] = message
    if message := email_error(email):
        errors["email"] = message
    if errors:
        return field_error_response(template, errors, **fields)
    if not mail_delivery.configured():
        return form_error(template, MAIL_UNAVAILABLE, 503, **fields)

    account = accounts.account_for(username)
    if (account and account["email"].casefold() == email.casefold()
            and (account["email_verified_at"] is not None) == (purpose == "reset")):
        send_link(account, purpose)

    return render_template(
        template, **fields,
        notice="입력 정보가 일치하고 발송이 가능하면 메일을 받을 수 있습니다. 도착하지 않으면 주소와 스팸함을 확인해 주세요.",
    )


@auth.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    return request_link("reset")


@auth.route("/verify-email/resend", methods=["GET", "POST"])
def resend_verification():
    return request_link("verify")


def complete_link(purpose):
    template = "auth/email-link.html"
    if request.method == "GET":
        return render_template(template, purpose=purpose)
    token = request.form.get("token", "")
    if not attempt(f"consume-{purpose}", 25):
        return form_error(template, "시도가 많습니다. 잠시 후 다시 시도해 주세요.", 429, purpose=purpose)
    if not TOKEN_FORMAT.fullmatch(token):
        return form_error(template, "유효하지 않은 링크입니다. 새 메일을 요청해 주세요.", purpose=purpose)

    password_hash = None
    if purpose == "reset":
        password = request.form.get("password", "")
        errors = password_errors(password, request.form.get("confirmation", ""))
        if errors:
            return field_error_response(template, errors, purpose=purpose, token=token)
        password_hash = generate_password_hash(password, method=PASSWORD_METHOD)

    if not accounts.consume_link(token, purpose, password_hash=password_hash):
        return form_error(template, "만료되었거나 이미 사용한 링크입니다. 새 메일을 요청해 주세요.", purpose=purpose)

    if purpose == "verify":
        flash("이메일 주소가 인증되었습니다.")
        return redirect(url_for("auth.login"), code=303)

    session.clear()
    flash("비밀번호를 변경했습니다. 새 비밀번호로 로그인해 주세요.")
    response = redirect(url_for("auth.login"), code=303)
    response.delete_cookie(SESSION_COOKIE, **cookie_options())
    return response


@auth.route("/verify-email", methods=["GET", "POST"])
def verify_email():
    return complete_link("verify")


@auth.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    return complete_link("reset")


@auth.post("/logout")
@login_required
def logout():
    accounts.end_session(g.login["token_hash"])
    session.clear()
    response = redirect(url_for("auth.login"), code=303)
    response.delete_cookie(SESSION_COOKIE, **cookie_options())
    return response
