import json
import unittest
from itertools import product
from werkzeug.datastructures import MultiDict
import test_fraud_v2 as fixture
import account_store
from defamation_questionnaire import merge_page,legacy_pages,RAW_HISTORY_KEY
from defamation_trial import build_defamation_trial
from defamation_result import build_defamation_result,load_precedents
from case_answers import load_case_answers
P1=dict(d_role='1',d_q1='1',d_q2=['3'],d_q3='1')
P2=dict(d_q4='2',d_q5='1',d_q6='4')
P3=dict(d_q7=['6'],d_q8=['5'],d_q9='1')

def pages_for(first=None,second=None,third=None):
    pages={}
    for n,data in enumerate((first or P1,second or P2,third or P3),1):
        pages=merge_page(pages,n,{k:{'value':v} for k,v in data.items()})
    return pages

class DefamationTests(unittest.TestCase):
    setUp=fixture.FraudV2Tests.setUp
    def post(self,n,data):
        with self.client.session_transaction() as s:s['csrf_token']='test'
        pairs=[(k,x) for k,v in data.items() for x in (v if isinstance(v,list) else [v])]
        return self.client.post(f'/cases/defamation/questions/{n}',data=MultiDict(pairs+[('csrf_token','test')]))
    def saved(self):
        with self.app.app_context(),account_store.database() as db:
            row=db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime='defamation'",(self.user['id'],)).fetchone()
            return json.loads(row['pages']) if row else {}
    def finish(self):
        for n,data in enumerate((P1,P2,P3),1):
            self.assertEqual(self.client.get(f'/cases/defamation/questions/{n}').status_code,200)
            self.assertEqual(self.post(n,data).status_code,303)
    def test_full_flow(self):
        self.finish()
        self.assertIn('가상재판 시작',self.client.get('/cases/defamation/summary').get_data(as_text=True))
        html=self.client.get('/cases/defamation/trial').get_data(as_text=True)
        self.assertIn('pixel-court-male.png',html)
        fields={a['name']:a.get('value') for _,a in fixture.Controls(html).controls if a.get('type')=='hidden'}
        self.assertEqual(self.client.post('/cases/defamation/trial/complete',data=fields).status_code,303)
        html=self.client.get('/cases/defamation/trial/result').get_data(as_text=True)
        self.assertEqual(html.count('<details '),3)
        for item in load_precedents():self.assertIn(item['url'],html)
        self.assertNotIn('공포심',html)
        self.assertNotIn('확정 무죄',html)
    def test_states_and_no_prose(self):
        self.finish()
        self.assertEqual(load_case_answers('defamation',self.saved()).states['d_q7']['state'],'none')
        self.post(3,{**P3,'d_q7':['7']})
        self.assertEqual(load_case_answers('defamation',self.saved()).states['d_q7']['state'],'unknown')
        self.assertEqual(load_case_answers('defamation',self.saved()).states['d_q8']['state'],'unconfirmed')
        for n in range(1,4):
            html=self.client.get(f'/cases/defamation/questions/{n}').get_data(as_text=True)
            self.assertNotIn('<textarea',html)
        self.assertEqual(self.post(3,{**P3,'d_q7':['1','6']}).status_code,422)
    def test_hidden_details(self):
        self.finish()
        self.post(2,{**P2,'d_audience':'1','d_spread':'2','d_q6':'1','d_truth_source':'1'})
        self.post(2,{**P2,'d_q4':'4'})
        for key in ('d_audience','d_spread','d_truth_source'):self.assertNotIn(key,self.saved()['2'])
        self.post(3,{**P3,'d_q7':['1'],'d_material_source':'1','d_material_content':['1','2']})
        self.post(3,{**P3,'d_q7':['1'],'d_material_source':'3'})
        self.assertNotIn('d_material_content',self.saved()['3'])
    def test_legacy_raw_preserved(self):
        from answer_fixtures import other_cases
        old=next(p for c,p in other_cases() if c=='defamation');old['3']['q9']={'value':'<script>old-text</script>'}
        raw=json.dumps(old,ensure_ascii=False,indent=3)
        with self.app.app_context(),account_store.database() as db:db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'defamation',raw))
        for path in ('summary','trial','trial/result','questions/1'):self.assertEqual(self.client.get('/cases/defamation/'+path).status_code,200)
        self.assertEqual(self.saved(),old)
        self.post(1,P1)
        self.assertEqual(legacy_pages(self.saved()),old)
        self.assertEqual(self.saved()['1'][RAW_HISTORY_KEY]['value'],raw)
        self.assertNotIn('<script>old-text</script>',self.client.get('/cases/defamation/questions/1').get_data(as_text=True))
    def test_links_require_joint_conditions(self):
        p=pages_for(second={**P2,'d_audience':'1','d_spread':'2'},third={**P3,'d_q7':['1'],'d_material_source':'1','d_material_content':['1','2']})
        self.assertEqual(build_defamation_trial(p)['cited'],['2015do12933'])
        p['3']['d_q9']['value']='5'
        self.assertEqual(build_defamation_trial(p)['cited'],[])
        p=pages_for(first={**P1,'d_q2':['2']},second={**P2,'d_q4':'3','d_q6':'1','d_truth_source':'1'},third={**P3,'d_q7':['1'],'d_q8':['2'],'d_purpose_source':'2','d_material_source':'1','d_material_content':['1','2','3']})
        self.assertEqual(build_defamation_trial(p)['cited'],['2022do4171'])
        p['2']['d_q4']['value']='1'
        self.assertEqual(build_defamation_trial(p)['cited'],[])
    def test_matrix_and_no_verdict(self):
        for kind,scope,source,truth in product(('1','4','6','7'),('1','2','3','4','5','6'),('1','4','5','6'),('1','4','5','6')):
            p=pages_for(first={**P1,'d_q1':kind},second={**P2,'d_q4':scope,'d_q6':truth},third={**P3,'d_q9':source})
            t=build_defamation_trial(p)
            self.assertEqual(t['cited'],[])
            self.assertEqual(t['lines'][-1]['speaker'],'judge')
            self.assertLess(len(t['lines']),25)
            self.assertTrue(all(x['speaker'] in ('judge','prosecutor','defense') for x in t['lines']))
            self.assertTrue(all(not m['verified'] for m in load_case_answers('defamation',p).materials))
    def test_access_csrf_and_stale_completion(self):
        self.finish()
        for path in ('trial','trial/result'):
            self.assertEqual(self.app.test_client().get('/cases/defamation/'+path).status_code,303)
            self.assertEqual(self.client.get('/cases/defamation/'+path+'?account_id=2').status_code,400)
            self.assertEqual(self.client.get('/cases/defamation/'+path+'?case_id=1').status_code,400)
        self.assertEqual(self.client.post('/cases/defamation/trial/complete').status_code,400)
        self.client.get('/cases/defamation/trial')
        self.assertEqual(self.client.post('/cases/defamation/trial/complete',data={'csrf_token':'test','revision':'wrong'}).location,'/cases/defamation/trial')

    def test_conflicting_scope_and_role_source(self):
        p=pages_for(first={**P1,'d_q2':['1']},second={**P2,'d_q4':'1'})
        trial=build_defamation_trial(p)
        self.assertEqual(trial['cited'],[])
        self.assertTrue(any('공개 설정과 실제 전달 범위' in x['text'] for x in trial['lines']))
        p=pages_for(third={**P3,'d_q8':['2'],'d_purpose_source':'1'})
        self.assertNotIn('d_purpose_source',p['3'])
