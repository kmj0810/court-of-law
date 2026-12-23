import os
from pathlib import Path
import secrets

from flask import Flask, g, make_response, redirect, render_template, request, url_for

import account_store
import saved_case_store
from auth import configure_auth, login_required
from crimes import CRIME_TYPES
from google_auth import configure_google
from questionnaire_routes import cases

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("LAWCOURT_SECRET_KEY") or secrets.token_hex(32),
    ACCOUNT_DB=os.environ.get("LAWCOURT_ACCOUNT_DB") or Path(app.instance_path) / "accounts.sqlite3",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=16 * 1024,
    ACCOUNT_LINK_ORIGIN=os.environ.get("LAWCOURT_BASE_URL", "http://127.0.0.1:5000").rstrip("/"),
)
from security_config import configure_security
configure_security(app)
configure_auth(app)
configure_google(app)
app.register_blueprint(cases)
with app.app_context():
    account_store.initialize()


@app.get("/")
def landing():
    return render_template("landing.html")


@app.route("/crimes", methods=["GET", "POST"])
@login_required
def select_crime():
    selected = g.login["selected_crime"]
    if selected not in CRIME_TYPES:
        selected = None

    if request.method == "POST":
        choices = request.form.getlist("crime")
        if len(choices) != 1 or choices[0] not in CRIME_TYPES:
            return render_choices(selected, error="목록에서 범죄 유형 하나를 선택해 주세요."), 400

        account_store.save_crime(g.login["token_hash"], choices[0])
        from saved_case_store import unified
        with account_store.database() as db:
            use_case_storage=unified(db)
        if choices[0] == 'fraud' or use_case_storage:
            from saved_case_store import available, create
            from flask import abort
            with account_store.database() as db:
                if not available(db):
                    abort(503, description='사건 저장 준비가 필요합니다. 기존 기록은 보존되어 있습니다.')
                case_id = create(db, g.login['account_id'],choices[0])
            return redirect(url_for('cases.questions', crime=choices[0], page=1, case_id=case_id), code=303)
        return redirect(url_for("cases.questions", crime=choices[0], page=1), code=303)

    with account_store.database() as db:
        all_crimes_ready=saved_case_store.unified(db)
    if selected and selected != "fraud" and not all_crimes_ready and request.args.get("ready") == "1":
        return redirect(url_for("cases.questions", crime=selected, page=1), code=303)
    return render_choices(selected)


def render_choices(selected, *, error=None):
    response = make_response(render_template("crimes.html", crimes=CRIME_TYPES,
                                             selected=selected, error=error))
    response.headers["Cache-Control"] = "no-store"
    return response
