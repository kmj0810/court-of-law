"""Actual-project injury integration tests with isolated synthetic databases."""
import json
import unittest
from copy import deepcopy
from itertools import product
from werkzeug.datastructures import MultiDict
import test_fraud_v2 as fixture
import account_store
from injury_questionnaire import merge_page, legacy_pages, RAW_HISTORY_KEY
from injury_trial import build_injury_trial
from injury_result import build_injury_result, load_precedents
from case_answers import load_case_answers

P1 = dict(i_role='1',i_q1=['1'],i_q2=['2'],i_q3='2')
P2 = dict(i_q4='2',i_q5='2',i_q6='1')
P3 = dict(i_q7=['6'],i_q8='1',i_q9='1')


def pages_for(first=None, second=None, third=None):
    pages = {}
    for n,data in enumerate((first or P1,second or P2,third or P3),1):
        pages = merge_page(pages,n,{k:{'value':v} for k,v in data.items()})
    return pages


class InjuryTests(unittest.TestCase):
    setUp = fixture.FraudV2Tests.setUp

    def post(self,n,data):
        with self.client.session_transaction() as s:
            s['csrf_token']='test'
        pairs=[(k,x) for k,v in data.items() for x in (v if isinstance(v,list) else [v])]
        return self.client.post(f'/cases/injury/questions/{n}',data=MultiDict(pairs+[('csrf_token','test')]))

    def saved(self):
        with self.app.app_context(),account_store.database() as db:
            row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='injury'",(self.user['id'],)).fetchone()
            return json.loads(row['pages']) if row else {}

    def seed(self,pages):
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?) ON CONFLICT(account_id,crime) DO UPDATE SET pages=excluded.pages',(self.user['id'],'injury',json.dumps(pages,ensure_ascii=False)))

    def finish(self):
        for n,data in enumerate((P1,P2,P3),1):
            self.assertEqual(self.client.get(f'/cases/injury/questions/{n}').status_code,200)
            self.assertEqual(self.post(n,data).status_code,303)
        self.assertEqual(self.client.get('/cases/injury/summary').status_code,200)

    def completion_fields(self):
        html=self.client.get('/cases/injury/trial').get_data(as_text=True)
        return {a['name']:a.get('value') for _,a in fixture.Controls(html).controls if a.get('type')=='hidden'}

    def test_full_flow_outcomes_and_sources(self):
        self.finish()
        self.assertIn('가상재판 시작',self.client.get('/cases/injury/summary').get_data(as_text=True))
        trial=self.client.get('/cases/injury/trial')
        self.assertEqual(trial.status_code,200)
        self.assertIn('pixel-court-male.png',trial.get_data(as_text=True))
        self.assertEqual(self.client.post('/cases/injury/trial/complete',data=self.completion_fields()).location,'/cases/injury/trial/result')
        html=self.client.get('/cases/injury/trial/result').get_data(as_text=True)
        for text in ('벌금 200만 원','원심 파기환송','벌금 20만 원','폭행죄 선고','단일 상해 한 건의 형 아님','무죄 확정 아님','판례 비교','법률·쟁점','자료·상담 준비'):
            self.assertIn(text,html)
        self.assertEqual(html.count('<details '),3)
        for item in load_precedents():
            self.assertIn(item['url'],html)
        self.assertNotIn('2019노4467',html)

    def test_choice_only_and_exclusive_selection(self):
        for n,data in enumerate((P1,P2,P3),1):
            html=self.client.get(f'/cases/injury/questions/{n}').get_data(as_text=True)
            self.assertNotIn('<textarea',html)
            self.assertNotIn('_other"',html)
            self.assertEqual(self.post(n,data).status_code,303)
        self.assertEqual(self.post(3,{**P3,'i_q7':['1','6']}).status_code,422)
        self.assertEqual(self.post(1,{**P1,'i_q1':['1','5']}).status_code,422)

    def test_none_unknown_unconfirmed_and_missing(self):
        self.finish()
        self.assertEqual(load_case_answers('injury',self.saved()).states['i_q7']['state'],'none')
        self.post(3,{**P3,'i_q7':['7']})
        self.assertEqual(load_case_answers('injury',self.saved()).states['i_q7']['state'],'unknown')
        self.post(3,{**P3,'i_q8':'6'})
        self.assertEqual(load_case_answers('injury',self.saved()).states['i_q8']['state'],'unconfirmed')
        pages=pages_for();pages['3'].pop('i_q7')
        case=load_case_answers('injury',pages)
        self.assertEqual(case.states['i_q7']['state'],'unanswered')
        self.assertEqual(case.states['i_record_content']['state'],'uncollected')

    def test_hidden_medical_content_and_explanation_removed(self):
        self.finish()
        detail={**P3,'i_q7':['1','2'],'i_record_source':'1','i_record_content':['2','4'],'i_record_when':'2','i_explain_source':'1','i_reason':['4']}
        self.assertEqual(self.post(3,detail).status_code,303)
        self.assertIn('i_record_content',self.saved()['3'])
        self.post(3,{**P3,**detail,'i_record_source':'3','i_explain_source':'4'})
        for key in ('i_record_content','i_record_when','i_reason'):
            self.assertNotIn(key,self.saved()['3'])
        self.post(3,{**P3,'i_q7':['6'],'i_record_source':'1','i_record_content':['1']})
        self.assertNotIn('i_record_source',self.saved()['3'])
        self.post(2,{**P2,'i_treatment':['1']})
        self.post(2,{**P2,'i_q4':'1','i_treatment':['1']})
        self.assertNotIn('i_treatment',self.saved()['2'])

    def test_role_changes_disallow_self_explanation(self):
        self.post(1,{**P1,'i_role':'2'});self.post(2,P2)
        self.assertEqual(self.post(3,{**P3,'i_explain_source':'7','i_reason':['1']}).status_code,303)
        self.post(1,P1)
        self.assertNotIn('i_explain_source',self.saved()['3'])
        self.assertNotIn('i_reason',self.saved()['3'])
        self.assertEqual(self.post(3,{**P3,'i_explain_source':'7'}).status_code,422)

    def test_legacy_raw_is_preserved_and_get_does_not_write(self):
        from answer_fixtures import other_cases
        old=next(p for crime,p in other_cases() if crime=='injury')
        old['3']['q9']={'value':'이전 자유입력 <원문>'}
        self.seed(old);before=deepcopy(self.saved())
        for path in ('summary','questions/1','trial','trial/result'):
            self.assertEqual(self.client.get('/cases/injury/'+path).status_code,200)
        self.assertEqual(self.saved(),before)
        self.assertTrue(build_injury_trial(old)['legacy'])
        self.assertEqual(build_injury_trial(old)['cited'],[])
        self.post(1,P1)
        self.assertEqual(legacy_pages(self.saved()),before)
        self.assertEqual(json.loads(self.saved()['1'][RAW_HISTORY_KEY]['value']),before)
        self.post(2,P2);self.post(3,P3)
        self.assertIn('이전 자유입력 &lt;원문&gt;',self.client.get('/cases/injury/summary').get_data(as_text=True))

    def test_dates_and_invalid_choices(self):
        self.post(1,P1)
        self.assertEqual(self.post(2,{**P2,'i_date':'2026-02-30'}).status_code,422)
        self.assertEqual(self.post(2,{**P2,'i_date':'2026-11-24'}).status_code,303)
        self.assertEqual(self.post(3,{**P3,'i_q9':'999'}).status_code,422)

    def test_citation_requires_reviewed_content_and_cause_issue(self):
        detail={**P3,'i_q7':['1'],'i_record_source':'1','i_record_content':['2'],'i_q8':'3'}
        trial=build_injury_trial(pages_for(third=detail))
        self.assertEqual(trial['cited'],['187945'])
        for change in ({'i_record_source':'2'},{'i_q8':'1'},{'i_record_content':['1']},{'i_q7':['7']},{'i_q9':'5'}):
            self.assertFalse(build_injury_trial(pages_for(third={**detail,**change}))['cited'])
        self.assertFalse(build_injury_trial(pages_for(first={**P1,'i_q1':['5']},third=detail))['cited'])
        self.assertFalse(build_injury_trial(pages_for(first={**P1,'i_q2':['6']},third=detail))['cited'])

    def test_photo_and_record_reference_not_automatic_guilt(self):
        detail={**P3,'i_q7':['1','2'],'i_q8':'4','i_record_source':'1'}
        trial=build_injury_trial(pages_for(third=detail))
        self.assertEqual(trial['cited'],['171405'])
        self.assertIn('폭행 자체는 인정해 벌금 20만 원',' '.join(l['text'] for l in trial['lines']))
        self.assertNotIn('178357',trial['cited'])

    def test_no_treatment_no_injury_does_not_infer_causality(self):
        trial=build_injury_trial(pages_for(first={**P1,'i_q1':['5']},second={**P2,'i_q4':'1','i_q5':'1'}))
        text=' '.join(l['text'] for l in trial['lines'])
        self.assertIn('숨은 부상을 가정하지 않고',text)
        self.assertIn('진단서가 없다는 것과 부상이 없다는 것은 같은 말이 아니',text)
        self.assertFalse(trial['cited'])
        self.assertNotIn('부상·증상에 관한 진술은',text)

    def test_saved_relogin_and_changed_answer_result(self):
        self.finish()
        self.assertIn('/cases/injury/trial/result',self.client.get('/cases/saved').get_data(as_text=True))
        with self.app.app_context():
            token=account_store.create_session(self.user['id'],self.user['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        self.assertEqual(self.client.get('/cases/injury/trial/result').status_code,200)
        self.post(3,{**P3,'i_q7':['1','2'],'i_q8':'4','i_record_source':'1'})
        self.assertEqual(build_injury_trial(self.saved())['cited'],['171405'])
        self.post(3,P3)
        self.assertFalse(build_injury_trial(self.saved())['cited'])

    def test_stale_completion_and_csrf(self):
        self.finish();data=self.completion_fields()
        self.assertEqual(self.client.post('/cases/injury/trial/complete',data={}).status_code,400)
        self.post(2,{**P2,'i_q4':'1'})
        self.assertEqual(self.client.post('/cases/injury/trial/complete',data=data).location,'/cases/injury/trial')

    def test_owner_guest_and_identifier_injection(self):
        self.finish();guest=self.app.test_client()
        for path in ('trial','trial/result'):
            self.assertIn('/login',guest.get('/cases/injury/'+path).location)
        with self.app.app_context():
            account_store.create_account('other','hash','other@example.test','female')
            other=account_store.account_for('other')
            token=account_store.create_session(other['id'],other['password_hash'],None,3600)
        guest.set_cookie('court_login',token)
        for path in ('trial','trial/result'):
            self.assertIn('/questions/1',guest.get('/cases/injury/'+path).location)
            for query in ('account_id='+str(self.user['id']),'case_id=1'):
                self.assertEqual(guest.get('/cases/injury/'+path+'?'+query).status_code,400)
        self.assertEqual(self.client.get('/cases/injury/trial/result').status_code,200)

    def test_matrix_preserves_boundaries(self):
        for injury,actions,timing,source in product((['1'],['5'],['6']),(['1'],['6'],['7']),('1','2','3','4','5','6'),('1','4','5')):
            trial=build_injury_trial(pages_for(first={**P1,'i_q1':injury,'i_q2':actions},third={**P3,'i_q8':timing,'i_explain_source':source,'i_reason':['4']}))
            self.assertTrue(all(l['speaker'] in ('judge','prosecutor','defense') for l in trial['lines']))
            self.assertIn('결과지',trial['lines'][-1]['text'])
            self.assertLessEqual(len(trial['cited']),1)
            if source in ('4','5'):
                self.assertFalse(any('당사자에게 직접 들었다는 설명' in l['text'] for l in trial['lines']))
            if actions in (['6'],['7']):
                self.assertFalse(any('문제 삼는 행동은' in l['text'] for l in trial['lines']))

    def test_comparison_does_not_verify_medical_contents(self):
        pages=pages_for(third={**P3,'i_q7':['1','2','3'],'i_record_source':'1','i_record_content':['3']})
        self.assertTrue(all(m['verified'] is False for m in load_case_answers('injury',pages).materials))
        for item in build_injury_result(pages)['cases']:
            for row in item['rows'][1:]:
                self.assertEqual(row['status'],'비교 불가')
        self.assertTrue(next(c for c in load_precedents() if c['id']=='178357')['multiple_offenses'])

    def test_other_account_edit_cannot_change_owner_record(self):
        self.finish()
        before=deepcopy(self.saved())
        with self.app.app_context():
            account_store.create_account('editor','hash','editor@example.test','male')
            other=account_store.account_for('editor')
            token=account_store.create_session(other['id'],other['password_hash'],None,3600)
        other_client=self.app.test_client()
        other_client.set_cookie('court_login',token)
        with other_client.session_transaction() as session:
            session['csrf_token']='other-test'
        payload={**P1,'i_role':'2','csrf_token':'other-test'}
        response=other_client.post('/cases/injury/questions/1?account_id='+str(self.user['id']),data=payload)
        self.assertEqual(response.status_code,400)
        self.assertEqual(self.saved(),before)
        self.post(2,{**P2,'i_q5':'3'})
        with self.app.app_context(),account_store.database() as db:
            row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='injury'",(other['id'],)).fetchone()
            self.assertIsNone(row)
