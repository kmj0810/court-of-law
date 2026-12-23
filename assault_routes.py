"""Assault flow on existing authenticated single-record storage; no schema changes."""
from flask import abort, g, redirect, render_template, request, session, url_for
from auth import login_required
from assault_trial import build_assault_trial
from assault_result import build_assault_result


def register_assault_routes(blueprint):
    def read_current():
        from questionnaire_routes import database, read_pages
        # read_pages validates both case ownership and crime before loading answers.
        if request.args.getlist('account_id'):
            abort(400)
        with database() as db:
            pages = read_pages(db, 'assault')
            account = db.execute('SELECT courtroom_design FROM accounts WHERE id=?',
                                 (g.login['account_id'],)).fetchone()
        return pages, account

    def missing_page(pages):
        from questionnaire_routes import first_incomplete, go_to_question
        missing = first_incomplete('assault', pages, 4)
        return go_to_question('assault', missing) if missing else None

    def marker(pages):
        from questionnaire_routes import trial_revision
        return dict(login=g.login['token_hash'], revision=trial_revision(pages), case=getattr(g,'current_case_id',None), crime='assault')

    @blueprint.get('/assault/trial')
    @login_required
    def assault_trial():
        pages, account = read_current()
        redirect_missing = missing_page(pages)
        if redirect_missing:
            return redirect_missing
        trial = build_assault_trial(pages)
        if trial['supported']:
            session['assault_trial_started'] = marker(pages)
        design = 'female' if account['courtroom_design'] == 'female' else 'male'
        return render_template('cases/assault-trial.html', trial=trial, design=design,
                               revision=marker(pages)['revision'])

    @blueprint.post('/assault/trial/complete')
    @login_required
    def complete_assault_trial():
        pages, _ = read_current()
        redirect_missing = missing_page(pages)
        if redirect_missing:
            return redirect_missing
        if not build_assault_trial(pages)['supported']:
            return redirect(url_for('cases.summary', crime='assault'), code=303)
        current = marker(pages)
        if request.form.get('revision') != current['revision'] or session.get('assault_trial_started') != current:
            return redirect(url_for('cases.assault_trial'), code=303)
        return redirect(url_for('cases.assault_result'), code=303)

    @blueprint.get('/assault/trial/result')
    @login_required
    def assault_result():
        pages, _ = read_current()
        redirect_missing = missing_page(pages)
        if redirect_missing:
            return redirect_missing
        trial = build_assault_trial(pages)
        if not trial['supported']:
            return redirect(url_for('cases.summary', crime='assault'), code=303)
        # Saved users may reopen current results without replaying the trial.
        return render_template('cases/assault-trial-result.html', crime='assault',
                               result=build_assault_result(pages), trial=trial)
