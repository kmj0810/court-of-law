"""Assault form/trial/result tests against actual project, isolated synthetic DBs."""
import json
import unittest
from copy import deepcopy
from itertools import product
from werkzeug.datastructures import MultiDict
import test_fraud_v2 as fixture
import account_store
from assault_questionnaire import merge_page,legacy_pages,RAW_HISTORY_KEY,states_for
from assault_trial import build_assault_trial
from assault_result import build_assault_result,load_precedents
from case_answers import load_case_answers

P1=dict(a_role='1',a_q1=['1'],a_q2='2',a_q3='1')
P2=dict(a_q4='1',a_q5='3',a_q6='1')
P3=dict(a_q7=['6'],a_q8='5',a_source='5')

def pages_for(first=None,second=None,third=None):
    pages={}
    for n,data in enumerate((first or P1,second or P2,third or P3),1):
        pages=merge_page(pages,n,{k:{'value':v} for k,v in data.items()})
    return pages

class AssaultTests(unittest.TestCase):
    setUp=fixture.FraudV2Tests.setUp

    def post(self,n,data):
        with self.client.session_transaction() as s:s['csrf_token']='test'
        pairs=[(k,x) for k,v in data.items() for x in (v if isinstance(v,list) else [v])]
        return self.client.post(f'/cases/assault/questions/{n}',data=MultiDict(pairs+[('csrf_token','test')]))

    def saved(self):
        with self.app.app_context(),account_store.database() as db:
            row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='assault'",(self.user['id'],)).fetchone()
            return json.loads(row['pages']) if row else {}

    def seed(self,pages):
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?) ON CONFLICT(account_id,crime) DO UPDATE SET pages=excluded.pages',(self.user['id'],'assault',json.dumps(pages,ensure_ascii=False)))

    def finish(self):
        for n,data in enumerate((P1,P2,P3),1):
            self.assertEqual(self.client.get(f'/cases/assault/questions/{n}').status_code,200)
            self.assertEqual(self.post(n,data).status_code,303)
        self.assertEqual(self.client.get('/cases/assault/summary').status_code,200)

    def complete(self):
        html=self.client.get('/cases/assault/trial').get_data(as_text=True)
        data={a['name']:a.get('value') for _,a in fixture.Controls(html).controls if a.get('type')=='hidden'}
        return self.client.post('/cases/assault/trial/complete',data=data)

    def test_three_pages_and_full_flow(self):
        self.finish()
        self.assertIn('가상재판 시작',self.client.get('/cases/assault/summary').get_data(as_text=True))
        trial=self.client.get('/cases/assault/trial')
        self.assertEqual(trial.status_code,200)
        self.assertIn('pixel-court-male.png',trial.get_data(as_text=True))
        self.assertEqual(self.complete().location,'/cases/assault/trial/result')
        html=self.client.get('/cases/assault/trial/result').get_data(as_text=True)
        for text in ('벌금 20만 원','무죄 판단 유지','공소기각','폭행 유죄','판례 비교','법률·쟁점','자료·상담 준비'):
            self.assertIn(text,html)
        self.assertEqual(html.count('<details '),3)
        for item in load_precedents():self.assertIn(item['url'],html)
        self.assertNotIn('2012노256',html)
        self.assertNotIn('2019노4467',html)

    def test_new_controls_do_not_allow_prose(self):
        for n in (1,2,3):
            if n>1:self.post(n-1,(P1,P2)[n-2])
            html=self.client.get(f'/cases/assault/questions/{n}').get_data(as_text=True)
            self.assertNotIn('<textarea',html)
            for _,a in fixture.Controls(html).controls:
                if a.get('name','').endswith('_other'):self.fail('New free-text input')
        self.assertEqual(self.post(3,{**P3,'a_q7':['1','6']}).status_code,422)

    def test_none_unknown_and_missing_remain_distinct(self):
        self.finish()
        self.assertEqual(load_case_answers('assault',self.saved()).states['a_q7']['state'],'none')
        self.post(3,{**P3,'a_q7':['7']})
        self.assertEqual(load_case_answers('assault',self.saved()).states['a_q7']['state'],'unknown')
        pages=pages_for();pages['3'].pop('a_q7')
        case=load_case_answers('assault',pages)
        self.assertEqual(case.states['a_q7']['state'],'unanswered')
        self.assertEqual(case.states['a_reason']['state'],'uncollected')
        self.assertEqual(case.states['a_date']['state'],'unanswered')

    def test_conditional_inputs_and_hidden_pruning(self):
        first={**P1,'a_q1':['4'],'a_contact':'2','a_q2':'1','a_family':'3'}
        self.assertEqual(self.post(1,first).status_code,303)
        self.post(2,{**P2,'a_q6':'3','a_medical':'1','a_cause':'2'})
        self.post(3,{**P3,'a_source':'1','a_reason':['4'],'a_procedure':'1','a_proc_when':'1','a_proc_source':'2'})
        self.post(1,P1)
        self.assertNotIn('a_contact',self.saved()['1'])
        self.assertNotIn('a_family',self.saved()['1'])
        self.post(2,P2)
        self.assertNotIn('a_medical',self.saved()['2'])
        self.post(3,{**P3,'a_reason':['4'],'a_proc_when':'1'})
        self.assertNotIn('a_reason',self.saved()['3'])
        self.assertNotIn('a_proc_when',self.saved()['3'])

    def test_role_changes_remove_invalid_direct_source(self):
        self.post(1,{**P1,'a_role':'2'});self.post(2,P2)
        self.assertEqual(self.post(3,{**P3,'a_source':'7','a_reason':['1']}).status_code,303)
        self.post(1,P1)
        self.assertNotIn('a_source',self.saved()['3'])
        self.assertNotIn('a_reason',self.saved()['3'])
        self.assertEqual(self.post(3,{**P3,'a_source':'7','a_reason':['1']}).status_code,422)
        self.post(1,{**P1,'a_role':'4'})
        self.assertEqual(self.post(3,{**P3,'a_procedure':'1','a_proc_source':'1'}).status_code,422)

    def test_legacy_raw_and_get_no_write(self):
        from answer_fixtures import other_cases
        old=next(p for crime,p in other_cases() if crime=='assault')
        old['3']['q9']={'value':'이전 자유입력 <원문>'}
        self.seed(old)
        before=deepcopy(self.saved())
        self.assertEqual(self.client.get('/cases/assault/summary').status_code,200)
        self.assertEqual(self.client.get('/cases/assault/questions/1').status_code,200)
        self.assertEqual(self.saved(),before)
        self.assertEqual(self.client.get('/cases/assault/trial/result').status_code,200)
        self.assertTrue(build_assault_trial(old)['legacy'])
        self.assertFalse(build_assault_trial(old)['cited'])
        self.post(1,P1)
        self.assertEqual(legacy_pages(self.saved()),before)
        self.assertEqual(json.loads(self.saved()['1'][RAW_HISTORY_KEY]['value']),before)
        self.assertNotIn('a_reason',self.saved().get('3',{}))

    def test_dates_and_source_validation(self):
        self.post(1,P1)
        self.assertEqual(self.post(2,{**P2,'a_date':'2026-02-30'}).status_code,422)
        self.assertEqual(self.post(2,{**P2,'a_date':'2026-11-24'}).status_code,303)
        self.assertEqual(self.post(3,{**P3,'a_source':'999'}).status_code,422)
        self.assertEqual(self.post(3,{**P3,'a_reason':['1']}).status_code,303)
        self.assertNotIn('a_reason',self.saved()['3'])

    def test_citation_injury_is_not_same_injury_assumption(self):
        pages=pages_for(second={**P2,'a_q6':'3'},third={**P3,'a_q7':['4']})
        trial=build_assault_trial(pages)
        self.assertEqual(trial['cited'],['171405'])
        self.assertIn('벌금 20만 원',' '.join(l['text'] for l in trial['lines']))
        self.assertFalse(build_assault_trial(pages_for(third={**P3,'a_q7':['4']}))['cited'])
        self.assertFalse(build_assault_trial(pages_for(first={**P1,'a_q1':['7']},second={**P2,'a_q6':'3'},third={**P3,'a_q7':['4']}))['cited'])

    def test_citation_intervention_requires_explanation(self):
        first={**P1,'a_q2':'1','a_family':'3','a_q3':'3'}
        third={**P3,'a_source':'1','a_reason':['4']}
        self.assertEqual(build_assault_trial(pages_for(first=first,third=third))['cited'],['209335'])
        self.assertFalse(build_assault_trial(pages_for(first=first,third={**third,'a_source':'4'}))['cited'])
        self.assertFalse(build_assault_trial(pages_for(first=first))['cited'])

    def test_procedure_requires_source_timing_and_scope(self):
        third={**P3,'a_special':['3'],'a_procedure':'1','a_proc_when':'1','a_proc_source':'1'}
        self.assertEqual(build_assault_trial(pages_for(third=third))['cited'],['231289'])
        for change in ({'a_proc_when':'4'},{'a_proc_when':'3'},{'a_proc_source':'4'},{'a_special':['2']},{'a_procedure':'3'}):
            self.assertFalse(build_assault_trial(pages_for(third={**third,**change}))['cited'])
        self.assertFalse(build_assault_trial(pages_for(second={**P2,'a_q6':'3'},third=third))['cited'])

    def test_saved_relogin_result_and_changed_answers(self):
        self.finish()
        self.assertIn('/cases/assault/trial/result',self.client.get('/cases/saved').get_data(as_text=True))
        with self.app.app_context():token=account_store.create_session(self.user['id'],self.user['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        self.assertEqual(self.client.get('/cases/assault/trial/result').status_code,200)
        self.post(2,{**P2,'a_q6':'3'})
        self.post(3,{**P3,'a_q7':['4']})
        self.assertIn('171405',build_assault_trial(self.saved())['cited'])
        self.post(2,P2)
        self.assertFalse(build_assault_trial(self.saved())['cited'])

    def test_stale_completion_and_csrf(self):
        self.finish();html=self.client.get('/cases/assault/trial').get_data(as_text=True)
        fields={a['name']:a.get('value') for _,a in fixture.Controls(html).controls if a.get('type')=='hidden'}
        self.assertEqual(self.client.post('/cases/assault/trial/complete',data={}).status_code,400)
        self.post(2,{**P2,'a_q6':'3'})
        self.assertEqual(self.client.post('/cases/assault/trial/complete',data=fields).location,'/cases/assault/trial')

    def test_owner_guest_and_identifier_injection(self):
        self.finish();guest=self.app.test_client()
        for path in ('trial','trial/result'):
            self.assertIn('/login',guest.get('/cases/assault/'+path).location)
        with self.app.app_context():
            account_store.create_account('other','hash','other@example.test','female')
            other=account_store.account_for('other')
            token=account_store.create_session(other['id'],other['password_hash'],None,3600)
        guest.set_cookie('court_login',token)
        for path in ('trial','trial/result'):
            self.assertIn('/questions/1',guest.get('/cases/assault/'+path).location)
            self.assertEqual(guest.get('/cases/assault/'+path+'?account_id='+str(self.user['id'])).status_code,400)
            self.assertEqual(guest.get('/cases/assault/'+path+'?case_id=1').status_code,400)
        self.assertEqual(self.client.get('/cases/assault/trial/result').status_code,200)

    def test_branch_matrix_roles_no_fabricated_explanations(self):
        for situation,actions,source in product(('1','2','3','4','5','6'),(['1'],['4'],['6'],['7']),('1','4','5')):
            first={**P1,'a_q3':situation,'a_q1':actions,'a_contact':'2'}
            third={**P3,'a_source':source,'a_reason':['4']}
            trial=build_assault_trial(pages_for(first=first,third=third))
            self.assertTrue(all(l['speaker'] in ('judge','prosecutor','defense') for l in trial['lines']))
            self.assertIn('결과지',trial['lines'][-1]['text'])
            self.assertLessEqual(len(trial['cited']),1)
            if source in ('4','5'):
                self.assertFalse(any('직접 들었다는 설명' in l['text'] for l in trial['lines']))
            if actions==['7']:
                self.assertFalse(any(l['text'].startswith('문제된 행동은') for l in trial['lines']))

    def test_material_content_not_verified_and_case_comparison_limits(self):
        pages=pages_for(third={**P3,'a_q7':['1','2','4']})
        self.assertTrue(all(m['verified'] is False for m in load_case_answers('assault',pages).materials))
        result=build_assault_result(pages)
        for item in result['cases']:
            for row in item['rows']:
                if row['label'].startswith(('부상','처벌불원','합의')):self.assertEqual(row['status'],'비교 불가')
        dismissed=next(item for item in result['cases'] if item['id']=='231289')
        self.assertEqual(dismissed['rows'][0]['status'],'비교 불가')
        self.assertIn('유무죄를 판단한 것은 아님',dismissed['rows'][0]['theirs'])
        self.assertTrue(all(item['combined_sentence'] is False for item in load_precedents()))
