"""Defamation questionnaire routes; use the existing per-account/crime storage."""
from flask import abort,g,redirect,render_template,request,url_for
from questionnaire import fields_for,validate
import defamation_questionnaire as defamation


def questions(page):
    # Imported lazily to keep the existing blueprint and storage entry points.
    from questionnaire_routes import database,read_pages,save_pages,first_incomplete,go_to_question
    from case_report import answer_details
    errors={}
    with database() as db:
        if request.method=='POST':db.execute('BEGIN IMMEDIATE')
        pages=read_pages(db,'defamation')
        answers=defamation.flatten(pages)
        answers[defamation.VERSION_KEY]={'value':'2'}
        prepared={key:dict(value) for key,value in pages.items()}
        prepared.setdefault('1',{})[defamation.VERSION_KEY]={'value':'2'}
        missing=first_incomplete('defamation',prepared,page)
        if missing:return go_to_question('defamation',missing)
        if request.method=='POST':
            action=request.form.get('action','next')
            if action not in ('back','next','refresh'):abort(400)
            candidate=dict(answers)
            for group in defamation.groups_for(page,answers,include_conditional=True):
                f=group[0];values=request.form.getlist(f.key)
                candidate[f.key]={'value':values if f.multiple else (values[0] if len(values)==1 else '')}
            fields=fields_for('defamation',page,candidate)
            current,errors=validate(fields,request.form,partial=action in ('back','refresh'))
            if not errors and action!='refresh':
                raw=None
                if not defamation.is_new(pages.get('1',{})):
                    row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='defamation'",(g.login['account_id'],)).fetchone()
                    raw=row['pages'] if row else None
                updated=defamation.merge_page(pages,page,current,raw_history=raw)
                save_pages(db,'defamation',updated)
                if action=='back':
                    return redirect(url_for('select_crime'),code=303) if page==1 else go_to_question('defamation',page-1)
                if page==3:return redirect(url_for('cases.summary',crime='defamation'),code=303)
                return go_to_question('defamation',page+1)
            answers=candidate
        old=defamation.legacy_pages(pages)
        legacy_sections=answer_details('defamation',old)[1] if old else []
    return render_template('cases/questions.html',crime='defamation',crime_name='명예훼손',page=page,
                           heading=defamation.HEADINGS[page-1],defamation_form=True,
                           groups=defamation.groups_for(page,answers,include_conditional=True),current=answers,
                           active_keys={g[0].key for g in defamation.groups_for(page,answers)},
                           context={k:v for k,v in answers.items() if k.startswith('d_')},
                           errors=errors,legacy_sections=legacy_sections,editing=request.args.get('edit')=='1'),422 if errors else 200
