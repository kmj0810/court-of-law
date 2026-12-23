"""Authenticated questionnaire and case summary views."""

import json
from hashlib import sha256
from copy import deepcopy
from datetime import date
from dataclasses import replace

from flask import Blueprint, abort, g, redirect, render_template, request, session, url_for

from account_store import database
import saved_case_store
from auth import login_required
from case_report import build_report, answer_details
from case_answers import load_case_answers
from crimes import CRIME_TYPES
from fraud_consultation import build_fraud_consultation
from loan_comparison import build_loan_comparison
from loan_trial import build_loan_trial
from questionnaire import complete, fields_for, groups_for, validate, is_active
from questionnaire_content import QUESTIONNAIRES

cases = Blueprint("cases", __name__, url_prefix="/cases")


@cases.context_processor
def presentation_helpers():
    from question_presentation import question_display
    saved = {key: value for key, value in combined(getattr(g, 'survey_saved_pages', {})).items()
             if not key.startswith('__')}
    return {"question_display": question_display, "survey_saved_answers": saved}



@cases.after_request
def private_response(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def read_pages(db, crime):
    if (crime == 'fraud' or saved_case_store.unified(db)) and 'case_id' in request.args:
        identifiers = request.args.getlist('case_id')
        if len(identifiers) != 1 or not identifiers[0].isascii() or not identifiers[0].isdigit() or len(identifiers[0]) > 18:
            abort(400)
        if not saved_case_store.available(db):
            abort(503)
        case_id = int(identifiers[0])
        record = saved_case_store.owned(db, g.login['account_id'], case_id)
        if record is None or record['crime'] != crime:
            abort(404)
        g.current_case_id = case_id
        g.current_case_crime = crime
        pages = json.loads(record['pages'])
        g.survey_saved_pages = deepcopy(pages)
        return pages
    row = db.execute(
        "SELECT pages FROM case_answers WHERE account_id = ? AND crime = ?",
        (g.login["account_id"], crime),
    ).fetchone()
    pages = json.loads(row["pages"]) if row else {}
    g.survey_saved_pages = deepcopy(pages)
    return pages


def save_pages(db, crime, pages):
    if getattr(g, 'current_case_id', None) is not None:
        if not saved_case_store.save(db, g.login['account_id'], g.current_case_id, pages):
            abort(404)
        return
    db.execute(
        """INSERT INTO case_answers (account_id, crime, pages) VALUES (?, ?, ?)
           ON CONFLICT(account_id, crime) DO UPDATE SET pages = excluded.pages""",
        (g.login["account_id"], crime, json.dumps(pages, ensure_ascii=False)),
    )


def combined(pages):
    return {key: answer for page in pages.values() for key, answer in page.items()}


def first_incomplete(crime, pages, before):
    answers = combined(pages)
    for page in range(1, before):
        if not complete(fields_for(crime, page, answers), pages.get(str(page), {})):
            return page
    return None


def go_to_question(crime, page):
    return redirect(url_for("cases.questions", crime=crime, page=page), code=303)


@cases.route("/<crime>/questions/<int:page>", methods=["GET", "POST"])
@login_required
def questions(crime, page):
    if crime not in CRIME_TYPES or page not in range(1, 4):
        abort(404)
    if crime == "fraud":
        return fraud_questions(page)
    if crime == "defamation":
        from defamation_questionnaire_routes import questions as defamation_questions
        return defamation_questions(page)
    if crime == "intimidation":
        from intimidation_questionnaire_routes import questions as intimidation_questions
        return intimidation_questions(page)
    if crime == "injury":
        from injury_questionnaire_routes import questions as injury_questions
        return injury_questions(page)
    if crime == "assault":
        from assault_questionnaire_routes import questions as assault_questions
        return assault_questions(page)
    if crime == "theft":
        from theft_questionnaire_routes import questions as theft_questions
        return theft_questions(page)
    errors = {}
    with database() as db:
        if request.method == "POST":
            db.execute("BEGIN IMMEDIATE")
        pages = read_pages(db, crime)
        missing = first_incomplete(crime, pages, page)
        if missing:
            return go_to_question(crime, missing)
        answers = combined(pages)
        current = pages.get(str(page), {})
        if request.method == "POST":
            action = request.form.get("action", "next")
            if action not in {"back", "next"}:
                abort(400)
            # Same-page branches use current submitted choices, even after a browser back.
            if page == 2:
                answers.update({key: {"value": request.form.get(key)} for key in ("q4", "q6")})
            fields = fields_for(crime, page, answers)
            current, errors = validate(fields, request.form, partial=action == "back")
            answers.update(current)
            if not errors:
                pages[str(page)] = current
                if page == 1 and "2" in pages:
                    active = {field.key for field in fields_for(crime, 2, combined(pages))}
                    pages["2"] = {key: value for key, value in pages["2"].items() if key in active}
                save_pages(db, crime, pages)
                if action == "back":
                    if page == 1:
                        return redirect(url_for("select_crime"), code=303)
                    return go_to_question(crime, page - 1)
                if page == 3:
                    return redirect(url_for("cases.summary", crime=crime), code=303)
                return go_to_question(crime, page + 1)
    return render_template(
        "cases/questions.html", crime=crime, crime_name=CRIME_TYPES[crime][0],
        page=page, heading=QUESTIONNAIRES[crime][page - 1][0],
        groups=groups_for(crime, page, answers, include_conditional=True),
        current=current, errors=errors,
        editing=request.args.get("edit") == "1",
    ), 422 if errors else 200


@cases.get("/<crime>/summary")
@login_required
def summary(crime):
    if crime not in CRIME_TYPES:
        abort(404)
    with database() as db:
        pages = read_pages(db, crime)
    missing = first_incomplete(crime, pages, 4)
    if missing:
        return go_to_question(crime, missing)
    report = build_report(crime, pages)
    new_fraud = crime == "fraud" and pages.get("1", {}).get("__form_version", {}).get("value") == "2"
    record_only = new_fraud and pages.get("1", {}).get("case_role", {}).get("value") != "1"
    consultation = build_fraud_consultation(pages, report=report) if crime == "fraud" and not record_only else None
    comparison = build_loan_comparison(pages) if crime == "fraud" else None
    trial = build_loan_trial(pages) if crime == "fraud" else None
    if crime == 'theft':
        from theft_trial import build_theft_trial
        trial = build_theft_trial(pages)
    if crime == 'assault':
        from assault_trial import build_assault_trial
        trial = build_assault_trial(pages)
    if crime == 'injury':
        from injury_trial import build_injury_trial
        trial = build_injury_trial(pages)
    if crime == 'intimidation':
        from intimidation_trial import build_intimidation_trial
        trial = build_intimidation_trial(pages)
    if crime == "defamation":
        from defamation_trial import build_defamation_trial
        trial = build_defamation_trial(pages)
    legacy_sections = []
    if crime == "defamation":
        from defamation_questionnaire import is_new as defamation_is_new, legacy_pages as defamation_legacy
        if defamation_is_new(pages.get("1", {})):
            old = defamation_legacy(pages)
            legacy_sections = answer_details("defamation", old)[1] if old else []
    if crime == 'intimidation':
        from intimidation_questionnaire import is_new as intimidation_is_new, legacy_pages as intimidation_legacy
        if intimidation_is_new(pages.get('1', {})):
            old = intimidation_legacy(pages)
            legacy_sections = answer_details('intimidation', old)[1] if old else []
    if crime == 'injury':
        from injury_questionnaire import is_new as injury_is_new, legacy_pages as injury_legacy
        if injury_is_new(pages.get('1', {})):
            old = injury_legacy(pages)
            legacy_sections = answer_details('injury', old)[1] if old else []
    if crime == 'assault':
        from assault_questionnaire import is_new as assault_is_new, legacy_pages as assault_legacy
        if assault_is_new(pages.get('1', {})):
            old = assault_legacy(pages)
            legacy_sections = answer_details('assault', old)[1] if old else []
    if new_fraud:
        from fraud_questionnaire import legacy_pages
        old = legacy_pages(pages)
        if old:
            legacy_sections = answer_details("fraud", old)[1]
    if crime == "theft":
        from theft_questionnaire import is_new, legacy_pages
        if is_new(pages.get("1", {})):
            old = legacy_pages(pages)
            legacy_sections = answer_details("theft", old)[1] if old else []
    return render_template("cases/fraud-record.html" if crime == "fraud" else "cases/summary.html", crime=crime, crime_name=CRIME_TYPES[crime][0],
                           report=report, consultation=consultation, legacy_sections=legacy_sections, comparison=comparison, trial=trial)



def fraud_questions(page):
    from fraud_questionnaire import VERSION_KEY, VERSION, HEADINGS, merge_page, legacy_pages

    errors = {}
    with database() as db:
        if request.method == "POST":
            db.execute("BEGIN IMMEDIATE")
        pages = read_pages(db, "fraud")
        answers = combined(pages)
        answers[VERSION_KEY] = {"value": VERSION}
        preserved_choices = {}
        for group in groups_for("fraud", page, answers, include_conditional=True):
            field = group[0]
            value = answers.get(field.key, {}).get("value")
            values = value if isinstance(value, list) else [value]
            preserved_choices[field.key] = [v for v in values if v in field.legacy_choices]
        for prior in range(1, page):
            if not complete(fields_for("fraud", prior, answers), answers):
                return go_to_question("fraud", prior)
        if request.method == "POST":
            action = request.form.get("action", "next")
            if action not in {"back", "next", "refresh"}:
                abort(400)
            all_fields = [f for group in groups_for("fraud", page, answers, include_conditional=True) for f in group]
            candidate = deepcopy(answers)
            submitted = request.form.copy()
            for field in all_fields:
                old = answers.get(field.key, {}).get("value")
                old_values = old if isinstance(old, list) else [old]
                posted = submitted.getlist(field.key)
                normal_old = [v for v in old_values if v is not None and v not in field.legacy_choices]
                if any(v in field.legacy_choices for v in old_values) and (not posted or set(posted) == set(normal_old)):
                    submitted.setlist(field.key, [v for v in old_values if v is not None])
                values = submitted.getlist(field.key)
                candidate[field.key] = {"value": values if field.multiple else (values[0] if len(values) == 1 else "")}
            fields = fields_for("fraud", page, candidate)
            saved_fields = {field.key: field for field in all_fields}
            fields = [replace(field, allowed_legacy=saved_fields[field.key].allowed_legacy) for field in fields]
            current, errors = validate(fields, submitted, partial=action in {"back", "refresh"})
            for key, answer in current.items():
                old = answers.get(key, {})
                if old.get("value") == answer.get("value") and "other" in old:
                    answer["other"] = old["other"]
                if key in {"q5", "attempt_when"}:
                    if old.get("value") != answer.get("value") or not old:
                        answer["answered_on"] = date.today().isoformat()
                    elif "answered_on" in old:
                        answer["answered_on"] = old["answered_on"]
            if not errors and action != "refresh":
                updated = merge_page(pages, page, current)
                for field in fields:
                    if field.key not in current:
                        updated[str(page)].pop(field.key, None)
                updated["1"]["__answered_on"] = {"value": date.today().isoformat()}
                save_pages(db, "fraud", updated)
                if action == "back":
                    return redirect(url_for("select_crime"), code=303) if page == 1 else go_to_question("fraud", page - 1)
                return redirect(url_for("cases.summary", crime="fraud"), code=303) if page == 3 else go_to_question("fraud", page + 1)
            answers = candidate
        current = answers
        old = legacy_pages(pages)
        legacy_sections = answer_details("fraud", old)[1] if old else []
    return render_template("cases/questions.html", crime="fraud", crime_name=CRIME_TYPES["fraud"][0],
                           page=page, heading=HEADINGS[page - 1], form_version=2,
                           groups=groups_for("fraud", page, answers, include_conditional=True),
                           current=current, errors=errors, legacy_sections=legacy_sections,
                           preserved_choices=preserved_choices,
                           active_keys={f.key for f in fields_for("fraud", page, answers)},
                           context={key: value for key, value in answers.items() if not key.startswith("__")
                                    and key not in {"q9", "payment", "goods", "attempt"}},
                           editing=request.args.get("edit") == "1"), 422 if errors else 200


@cases.get("/fraud/trial")
@login_required
def loan_trial():
    with database() as db:
        pages = read_pages(db, "fraud")
        account = db.execute("SELECT courtroom_design FROM accounts WHERE id = ?", (g.login["account_id"],)).fetchone()
    missing = first_incomplete("fraud", pages, 4)
    if missing:
        return go_to_question("fraud", missing)
    design = "female" if account["courtroom_design"] == "female" else "male"
    trial = build_loan_trial(pages)
    revision = trial_revision(pages)
    if trial['supported']:
        session['loan_trial_started'] = trial_marker(revision)
    return render_template("cases/loan-trial.html", trial=trial, design=design, revision=revision)


def trial_revision(pages):
    """Bind the flow to saved answers without storing case content in the cookie."""
    return sha256(json.dumps(pages, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def trial_marker(revision):
    return {'login': g.login['token_hash'], 'revision': revision, 'case': getattr(g, 'current_case_id', None)}


@cases.post('/fraud/trial/complete')
@login_required
def complete_loan_trial():
    with database() as db:
        pages = read_pages(db, 'fraud')
    missing = first_incomplete('fraud', pages, 4)
    if missing:
        return go_to_question('fraud', missing)
    if not build_loan_trial(pages)['supported']:
        return redirect(url_for('cases.summary', crime='fraud'), code=303)
    revision = trial_revision(pages)
    if (request.form.get('revision') != revision or
            session.get('loan_trial_started') != trial_marker(revision)):
        return redirect(url_for('cases.loan_trial'), code=303)
    session['loan_trial_completed'] = trial_marker(revision)
    return redirect(url_for('cases.loan_trial_result'), code=303)


@cases.get('/fraud/trial/result')
@login_required
def loan_trial_result():
    with database() as db:
        pages = read_pages(db, 'fraud')
    missing = first_incomplete('fraud', pages, 4)
    if missing:
        return go_to_question('fraud', missing)
    trial = build_loan_trial(pages)
    if not trial['supported']:
        return redirect(url_for('cases.summary', crime='fraud'), code=303)
    if getattr(g, 'current_case_id', None) is None and session.get('loan_trial_completed') != trial_marker(trial_revision(pages)):
        return redirect(url_for('cases.loan_trial'), code=303)
    report = build_report('fraud', pages)
    return render_template('cases/loan-trial-result.html', crime='fraud', report=report,
                           trial=trial, consultation=build_fraud_consultation(pages, report=report),
                           comparison=build_loan_comparison(pages))


_RESULT_ENDPOINTS = {crime:'cases.'+crime+'_result' for crime in CRIME_TYPES if crime!='fraud'}
_RESULT_ENDPOINTS['fraud']='cases.loan_trial_result'
_CASE_ENDPOINTS = {'cases.questions','cases.summary','cases.loan_trial','cases.complete_loan_trial','cases.loan_trial_result'}
for _crime in CRIME_TYPES:
    if _crime!='fraud':
        _CASE_ENDPOINTS.update({'cases.'+_crime+'_trial','cases.complete_'+_crime+'_trial',_RESULT_ENDPOINTS[_crime]})


def endpoint_crime(endpoint, values):
    if values.get('crime') in CRIME_TYPES:
        return values['crime']
    for crime in CRIME_TYPES:
        if crime!='fraud' and endpoint in {'cases.'+crime+'_trial','cases.complete_'+crime+'_trial',_RESULT_ENDPOINTS[crime]}:
            return crime
    return 'fraud'


@cases.url_defaults
def keep_case_in_links(endpoint, values):
    case_id=getattr(g,'current_case_id',None)
    if case_id is not None and endpoint in _CASE_ENDPOINTS and endpoint_crime(endpoint,values)==getattr(g,'current_case_crime','fraud'):
        values.setdefault('case_id',case_id)


@cases.before_request
def select_record_for_legacy_address():
    if request.endpoint not in _CASE_ENDPOINTS:
        return None
    if 'account_id' in request.args:
        abort(400)
    crime=endpoint_crime(request.endpoint,request.view_args or {})
    with database() as db:
        if 'case_id' in request.args:
            if crime!='fraud' and not saved_case_store.unified(db):
                abort(400)
            return None
        if saved_case_store.available(db) and (crime=='fraud' or saved_case_store.unified(db)):
            return redirect(url_for('cases.saved_case_list'),code=303)
    return None


@cases.get('/home')
@login_required
def account_home():
    return render_template('cases/account-home.html')


@cases.get('/saved')
@login_required
def saved_case_list():
    records = []
    with database() as db:
        ready = saved_case_store.available(db)
        all_crimes_ready = saved_case_store.unified(db)
        if ready:
            for row in saved_case_store.list_owned(db, g.login['account_id']):
                pages = json.loads(row['pages'])
                crime=row['crime']
                missing=first_incomplete(crime,pages,4)
                if crime=='fraud':
                    supported=missing is None and build_loan_trial(pages)['supported']
                    deal=load_case_answers('fraud',pages).value('q1')
                    deal_name={'1':'금전 대여','2':'물품 거래','3':'투자·수익 약속','4':'서비스·계약 거래'}.get(deal)
                    title='사기 · '+deal_name if deal_name else '사기 사건'
                else:
                    supported=missing is None
                    title=CRIME_TYPES[crime][0]+' 사건'
                records.append(dict(id=row['id'],crime=crime,title=title,created_at=row['created_at'],
                                    updated_at=row['updated_at'],missing=missing,supported=supported,
                                    result_endpoint=_RESULT_ENDPOINTS[crime]))
        other_records = db.execute("SELECT crime FROM case_answers WHERE account_id=? AND crime != 'fraud'",
                                   (g.login['account_id'],)).fetchall()
    return render_template('cases/saved-cases.html', records=records, ready=ready,
                           other_records=[] if all_crimes_ready else [r['crime'] for r in other_records if r['crime'] in CRIME_TYPES],
                           crime_types=CRIME_TYPES)


@cases.post('/fraud/new')
@login_required
def new_fraud_case():
    with database() as db:
        if not saved_case_store.available(db):
            abort(503, description='사건 저장 준비가 필요합니다. 기존 기록은 보존되어 있습니다.')
        case_id = saved_case_store.create(db, g.login['account_id'])
    return redirect(url_for('cases.questions', crime='fraud', page=1, case_id=case_id), code=303)


@cases.post('/saved/<int:case_id>/delete')
@login_required
def delete_saved_case(case_id):
    if case_id < 1 or case_id > 999999999999999999:
        abort(400)
    if request.form.get('confirmation') != 'delete':
        abort(400)
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        if not saved_case_store.available(db):
            abort(503)
        try:
            deleted = saved_case_store.delete_owned(db, g.login['account_id'], case_id)
        except ValueError as error:
            abort(409, description=str(error))
        if not deleted:
            abort(404)
    for key in ('loan_trial_started', 'loan_trial_completed'):
        if session.get(key, {}).get('case') == case_id:
            session.pop(key, None)
    return redirect(url_for('cases.saved_case_list'), code=303)


from theft_routes import register_theft_routes
register_theft_routes(cases)


from assault_routes import register_assault_routes
register_assault_routes(cases)


from injury_routes import register_injury_routes
register_injury_routes(cases)


from intimidation_routes import register_intimidation_routes
register_intimidation_routes(cases)

from defamation_routes import register_defamation_routes
register_defamation_routes(cases)
