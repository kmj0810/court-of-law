"""Theft questionnaire routes; use the existing per-account/crime storage."""
from flask import abort,g,redirect,render_template,request,url_for
from questionnaire import fields_for,validate
import theft_questionnaire as theft


def questions(page):
    # Imported lazily to keep the existing blueprint and storage entry points.
    from questionnaire_routes import database,read_pages,save_pages,first_incomplete,go_to_question
    from case_report import answer_details
    errors={}
    with database() as db:
        if request.method=='POST':db.execute('BEGIN IMMEDIATE')
        pages=read_pages(db,'theft')
        answers=theft.flatten(pages)
        answers[theft.VERSION_KEY]={'value':'2'}
        prepared={key:dict(value) for key,value in pages.items()}
        prepared.setdefault('1',{})[theft.VERSION_KEY]={'value':'2'}
        missing=first_incomplete('theft',prepared,page)
        if missing:return go_to_question('theft',missing)
        if request.method=='POST':
            action=request.form.get('action','next')
            if action not in ('back','next','refresh'):abort(400)
            candidate=dict(answers)
            for group in theft.groups_for(page,answers,include_conditional=True):
                f=group[0];values=request.form.getlist(f.key)
                candidate[f.key]={'value':values if f.multiple else (values[0] if len(values)==1 else '')}
            fields=fields_for('theft',page,candidate)
            current,errors=validate(fields,request.form,partial=action in ('back','refresh'))
            checked=dict(candidate);checked.update(current)
            if page==2 and not errors:errors.update(theft.conflicts(checked))
            if not errors and action!='refresh':
                raw=None
                if not theft.is_new(pages.get('1',{})):
                    row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='theft'",(g.login['account_id'],)).fetchone()
                    raw=row['pages'] if row else None
                updated=theft.merge_page(pages,page,current,raw_history=raw)
                save_pages(db,'theft',updated)
                if action=='back':
                    return redirect(url_for('select_crime'),code=303) if page==1 else go_to_question('theft',page-1)
                if page==3:return redirect(url_for('cases.summary',crime='theft'),code=303)
                return go_to_question('theft',page+1)
            answers=candidate
        old=theft.legacy_pages(pages)
        legacy_sections=answer_details('theft',old)[1] if old else []
    return render_template('cases/questions.html',crime='theft',crime_name='절도',page=page,
                           heading=theft.HEADINGS[page-1],theft_form=True,
                           groups=theft.groups_for(page,answers,include_conditional=True),current=answers,
                           active_keys={g[0].key for g in theft.groups_for(page,answers)},
                           context={k:v for k,v in answers.items() if k.startswith('t_')},
                           errors=errors,legacy_sections=legacy_sections,editing=request.args.get('edit')=='1'),422 if errors else 200
