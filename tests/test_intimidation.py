"""Current-project intimidation integration tests using isolated synthetic DBs."""
import json
import unittest
from copy import deepcopy
from itertools import product
from werkzeug.datastructures import MultiDict
import test_fraud_v2 as fixture
import account_store
from intimidation_questionnaire import merge_page, legacy_pages, RAW_HISTORY_KEY
from intimidation_trial import build_intimidation_trial
from intimidation_result import build_intimidation_result, load_precedents
from case_answers import load_case_answers

P1 = dict(h_role='1',h_q1=['1'],h_q2=['3'],h_q3='2')
P2 = dict(h_q4='1',h_q5='1',h_q6='2',h_receipt='1')
P3 = dict(h_q7=['6'],h_q8='1',h_q9='1')


def pages_for(first=None,second=None,third=None):
    pages = {}
    for n,data in enumerate((first or P1,second or P2,third or P3),1):
        pages = merge_page(pages,n,{k:{'value':v} for k,v in data.items()})
    return pages


class IntimidationTests(unittest.TestCase):
    setUp = fixture.FraudV2Tests.setUp

    def post(self,n,data):
        with self.client.session_transaction() as s:
            s['csrf_token']='test'
        pairs=[(k,x) for k,v in data.items() for x in (v if isinstance(v,list) else [v])]
        return self.client.post(f'/cases/intimidation/questions/{n}',data=MultiDict(pairs+[('csrf_token','test')]))

    def saved(self):
        with self.app.app_context(),account_store.database() as db:
            row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='intimidation'",(self.user['id'],)).fetchone()
            return json.loads(row['pages']) if row else {}

    def seed(self,pages):
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?) ON CONFLICT(account_id,crime) DO UPDATE SET pages=excluded.pages',(self.user['id'],'intimidation',json.dumps(pages,ensure_ascii=False)))

    def finish(self):
        for n,data in enumerate((P1,P2,P3),1):
            self.assertEqual(self.client.get(f'/cases/intimidation/questions/{n}').status_code,200)
            self.assertEqual(self.post(n,data).status_code,303)
        self.assertEqual(self.client.get('/cases/intimidation/summary').status_code,200)

    def completion_fields(self):
        html=self.client.get('/cases/intimidation/trial').get_data(as_text=True)
        return {a['name']:a.get('value') for _,a in fixture.Controls(html).controls if a.get('type')=='hidden'}

    def test_full_flow_and_official_outcomes(self):
        self.finish()
        self.assertIn('가상재판 시작',self.client.get('/cases/intimidation/summary').get_data(as_text=True))
        self.assertIn('pixel-court-male.png',self.client.get('/cases/intimidation/trial').get_data(as_text=True))
        self.assertEqual(self.client.post('/cases/intimidation/trial/complete',data=self.completion_fields()).location,'/cases/intimidation/trial/result')
        html=self.client.get('/cases/intimidation/trial/result').get_data(as_text=True)
        for text in ('협박 유죄 유지','상고기각','무죄','원심 파기환송','무죄·공소기각 확정 아님','판례 비교','법률·쟁점','자료·상담 준비'):
            self.assertIn(text,html)
        self.assertEqual(html.count('<details '),3)
        for item in load_precedents():
            self.assertIn(item['url'],html)
        self.assertNotIn('징역 6개월',html)
        self.assertNotIn('진료 기록',html)
        self.assertNotIn('진단서',html)

    def test_no_prose_and_exclusive_options(self):
        for n,data in enumerate((P1,P2,P3),1):
            html=self.client.get(f'/cases/intimidation/questions/{n}').get_data(as_text=True)
            self.assertNotIn('<textarea',html)
            self.assertNotIn('_other"',html)
            self.assertEqual(self.post(n,data).status_code,303)
        self.assertEqual(self.post(1,{**P1,'h_q1':['1','7']}).status_code,422)
        self.assertEqual(self.post(3,{**P3,'h_q7':['1','6']}).status_code,422)

    def test_distinct_none_unknown_unconfirmed_missing(self):
        self.finish()
        self.assertEqual(load_case_answers('intimidation',self.saved()).states['h_q7']['state'],'none')
        self.post(3,{**P3,'h_q7':['7']})
        self.assertEqual(load_case_answers('intimidation',self.saved()).states['h_q7']['state'],'unknown')
        self.post(3,{**P3,'h_q8':'4'})
        self.assertEqual(load_case_answers('intimidation',self.saved()).states['h_q8']['state'],'unconfirmed')
        pages=pages_for();pages['3'].pop('h_q7')
        case=load_case_answers('intimidation',pages)
        self.assertEqual(case.states['h_q7']['state'],'unanswered')
        self.assertEqual(case.states['h_material_content']['state'],'uncollected')

    def test_hidden_inputs_not_reused(self):
        self.post(1,{**P1,'h_q2':['6'],'h_via':'1','h_q3':'1','h_family':'3'})
        self.post(2,P2)
        detail={**P3,'h_q7':['1'],'h_material_source':'1','h_material_content':['1','2'],'h_procedure':'1','h_proc_when':'1','h_proc_source':'1'}
        self.post(3,detail)
        self.post(1,P1)
        self.assertNotIn('h_via',self.saved()['1'])
        self.assertNotIn('h_family',self.saved()['1'])
        self.post(3,{**detail,'h_material_source':'3','h_procedure':'4'})
        for key in ('h_material_content','h_proc_when','h_proc_source'):
            self.assertNotIn(key,self.saved()['3'])
        self.post(3,{**detail,'h_q7':['6']})
        self.assertNotIn('h_material_source',self.saved()['3'])

    def test_role_controls_procedure_source(self):
        self.finish()
        self.post(3,{**P3,'h_procedure':'1','h_proc_source':'1'})
        self.post(1,{**P1,'h_role':'4'})
        self.assertNotIn('h_proc_source',self.saved()['3'])
        self.assertEqual(self.post(3,{**P3,'h_procedure':'1','h_proc_source':'1'}).status_code,422)

    def test_legacy_original_and_raw_preserved(self):
        from answer_fixtures import other_cases
        old=next(p for crime,p in other_cases() if crime=='intimidation')
        old['3']['q9']={'value':'과거 표현 <원문>'}
        self.seed(old);before=deepcopy(self.saved())
        for path in ('summary','questions/1','trial','trial/result'):
            self.assertEqual(self.client.get('/cases/intimidation/'+path).status_code,200)
        self.assertEqual(self.saved(),before)
        self.assertTrue(build_intimidation_trial(old)['legacy'])
        self.assertEqual(build_intimidation_trial(old)['cited'],[])
        self.post(1,P1)
        self.assertEqual(legacy_pages(self.saved()),before)
        self.assertEqual(json.loads(self.saved()['1'][RAW_HISTORY_KEY]['value']),before)
        self.post(2,P2);self.post(3,P3)
        self.assertIn('과거 표현 &lt;원문&gt;',self.client.get('/cases/intimidation/summary').get_data(as_text=True))

    def test_dates_and_required_receipt(self):
        self.post(1,P1)
        self.assertEqual(self.post(2,{**P2,'h_date':'2026-02-30'}).status_code,422)
        self.assertEqual(self.post(2,{**P2,'h_receipt':''}).status_code,422)
        self.assertEqual(self.post(2,{**P2,'h_date':'2026-11-24'}).status_code,303)
        self.assertEqual(self.post(3,{**P3,'h_q9':'999'}).status_code,422)

    def test_acquittal_reference_requires_multiple_conditions(self):
        first={**P1,'h_q2':['1']}
        second={**P2,'h_q5':'5','h_q6':'3'}
        third={**P3,'h_q8':'3','h_q7':['2'],'h_material_source':'1','h_material_content':['1','2']}
        self.assertEqual(build_intimidation_trial(pages_for(first,second,third))['cited'],['182937'])
        for change in ({'h_material_source':'2'},{'h_material_content':['1']},{'h_q9':'5'}):
            self.assertFalse(build_intimidation_trial(pages_for(first,second,{**third,**change}))['cited'])
        self.assertFalse(build_intimidation_trial(pages_for(first,{**second,'h_receipt':'3'},third))['cited'])

    def test_third_party_reference_is_law_only(self):
        first={**P1,'h_q1':['3'],'h_q2':['2'],'h_q3':'3'}
        third={**P3,'h_q7':['2'],'h_material_source':'1','h_material_content':['1','2']}
        trial=build_intimidation_trial(pages_for(first,{**P2,'h_q5':'2'},third))
        self.assertEqual(trial['cited'],['2010do1017'])
        text=' '.join(l['text'] for l in trial['lines'])
        self.assertIn('그 사건은 임원과 회사의 관계',text)
        self.assertNotIn('이 사건의 회사',text)
        self.assertFalse(build_intimidation_trial(pages_for(first,P2,third))['cited'])

    def test_procedure_reference_not_automatic_dismissal(self):
        third={**P3,'h_special':['6'],'h_procedure':'1','h_proc_when':'1','h_proc_source':'2'}
        trial=build_intimidation_trial(pages_for(third=third))
        self.assertEqual(trial['cited'],['225851'])
        self.assertIn('곧바로 무죄나 공소기각을 선고한 것은 아닙니다',' '.join(l['text'] for l in trial['lines']))
        for change in ({'h_proc_when':'2'},{'h_proc_source':'4'},{'h_special':['2']},{'h_special':['7']},{'h_procedure':'3'}):
            self.assertFalse(build_intimidation_trial(pages_for(third={**third,**change}))['cited'])

    def test_non_delivery_and_conflicts_do_not_create_fear(self):
        pages=pages_for(second={**P2,'h_receipt':'3'},third={**P3,'h_q9':'2'})
        text=' '.join(l['text'] for l in build_intimidation_trial(pages)['lines'])
        self.assertIn('도달하지 않았다는 응답',text)
        self.assertNotIn('위해를 걱정하거나 피했다는 응답',text)
        conflict=build_intimidation_trial(pages_for(second={**P2,'h_receipt':'3'}))
        self.assertIn('답변이 함께 있습니다',' '.join(l['text'] for l in conflict['lines']))
        self.assertFalse(conflict['cited'])

    def test_saved_relogin_and_update(self):
        self.finish()
        self.assertIn('/cases/intimidation/trial/result',self.client.get('/cases/saved').get_data(as_text=True))
        with self.app.app_context():
            token=account_store.create_session(self.user['id'],self.user['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        self.assertEqual(self.client.get('/cases/intimidation/trial/result').status_code,200)
        self.post(2,{**P2,'h_receipt':'3'});self.post(3,{**P3,'h_q9':'2'})
        self.assertIn('도달하지 않았다는 응답',' '.join(l['text'] for l in build_intimidation_trial(self.saved())['lines']))

    def test_csrf_and_stale_trial(self):
        self.finish();data=self.completion_fields()
        self.assertEqual(self.client.post('/cases/intimidation/trial/complete',data={}).status_code,400)
        self.post(2,{**P2,'h_q6':'3'})
        self.assertEqual(self.client.post('/cases/intimidation/trial/complete',data=data).location,'/cases/intimidation/trial')

    def test_owner_guest_and_cross_account_edit(self):
        self.finish();before=deepcopy(self.saved());guest=self.app.test_client()
        for path in ('trial','trial/result'):
            self.assertIn('/login',guest.get('/cases/intimidation/'+path).location)
        with self.app.app_context():
            account_store.create_account('other','hash','other@example.test','female')
            other=account_store.account_for('other')
            token=account_store.create_session(other['id'],other['password_hash'],None,3600)
        guest.set_cookie('court_login',token)
        for path in ('trial','trial/result'):
            self.assertIn('/questions/1',guest.get('/cases/intimidation/'+path).location)
            self.assertEqual(guest.get('/cases/intimidation/'+path+'?account_id='+str(self.user['id'])).status_code,400)
            self.assertEqual(guest.get('/cases/intimidation/'+path+'?case_id=1').status_code,400)
        with guest.session_transaction() as s:
            s['csrf_token']='other-test'
        self.assertEqual(guest.post('/cases/intimidation/questions/1?account_id='+str(self.user['id']),data={**P1,'h_role':'2','csrf_token':'other-test'}).status_code,400)
        self.assertEqual(self.saved(),before)

    def test_branch_matrix_no_generated_quotations(self):
        for kind,method,receipt,source in product((['1'],['5'],['7'],['8']),(['1'],['3'],['5'],['6']),('1','2','3','4','5','6'),('1','4','5')):
            trial=build_intimidation_trial(pages_for(first={**P1,'h_q1':kind,'h_q2':method},second={**P2,'h_receipt':receipt},third={**P3,'h_q9':source}))
            self.assertLessEqual(len(trial['cited']),1)
            self.assertTrue(all(l['speaker'] in ('judge','prosecutor','defense') for l in trial['lines']))
            self.assertIn('결과지',trial['lines'][-1]['text'])
            text=' '.join(l['text'] for l in trial['lines'])
            for invented in ('죽여 버리겠다','칼을 들고','집에 찾아가','피고인: 네'):
                self.assertNotIn(invented,text)
            if kind in (['7'],['8']):
                self.assertNotIn('문제 삼는 내용은',text)

    def test_materials_and_comparison_limits(self):
        pages=pages_for(third={**P3,'h_q7':['1','2','3'],'h_material_source':'1','h_material_content':['1','2']})
        self.assertTrue(all(m['verified'] is False for m in load_case_answers('intimidation',pages).materials))
        for item in build_intimidation_result(pages)['cases']:
            for row in item['rows'][1:]:
                self.assertEqual(row['status'],'비교 불가')
