"""Intimidation questionnaire routes; use the existing per-account/crime storage."""
from flask import abort,g,redirect,render_template,request,url_for
from questionnaire import fields_for,validate
import intimidation_questionnaire as intimidation


def questions(page):
    # Imported lazily to keep the existing blueprint and storage entry points.
    from questionnaire_routes import database,read_pages,save_pages,first_incomplete,go_to_question
    from case_report import answer_details
    errors={}
    with database() as db:
        if request.method=='POST':db.execute('BEGIN IMMEDIATE')
        pages=read_pages(db,'intimidation')
        answers=intimidation.flatten(pages)
        answers[intimidation.VERSION_KEY]={'value':'2'}
        prepared={key:dict(value) for key,value in pages.items()}
        prepared.setdefault('1',{})[intimidation.VERSION_KEY]={'value':'2'}
        missing=first_incomplete('intimidation',prepared,page)
        if missing:return go_to_question('intimidation',missing)
        if request.method=='POST':
            action=request.form.get('action','next')
            if action not in ('back','next','refresh'):abort(400)
            candidate=dict(answers)
            for group in intimidation.groups_for(page,answers,include_conditional=True):
                f=group[0];values=request.form.getlist(f.key)
                candidate[f.key]={'value':values if f.multiple else (values[0] if len(values)==1 else '')}
            fields=fields_for('intimidation',page,candidate)
            current,errors=validate(fields,request.form,partial=action in ('back','refresh'))
            if not errors and action!='refresh':
                raw=None
                if not intimidation.is_new(pages.get('1',{})):
                    row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='intimidation'",(g.login['account_id'],)).fetchone()
                    raw=row['pages'] if row else None
                updated=intimidation.merge_page(pages,page,current,raw_history=raw)
                save_pages(db,'intimidation',updated)
                if action=='back':
                    return redirect(url_for('select_crime'),code=303) if page==1 else go_to_question('intimidation',page-1)
                if page==3:return redirect(url_for('cases.summary',crime='intimidation'),code=303)
                return go_to_question('intimidation',page+1)
            answers=candidate
        old=intimidation.legacy_pages(pages)
        legacy_sections=answer_details('intimidation',old)[1] if old else []
    return render_template('cases/questions.html',crime='intimidation',crime_name='협박',page=page,
                           heading=intimidation.HEADINGS[page-1],intimidation_form=True,
                           groups=intimidation.groups_for(page,answers,include_conditional=True),current=answers,
                           active_keys={g[0].key for g in intimidation.groups_for(page,answers)},
                           context={k:v for k,v in answers.items() if k.startswith('h_')},
                           errors=errors,legacy_sections=legacy_sections,editing=request.args.get('edit')=='1'),422 if errors else 200
