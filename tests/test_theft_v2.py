"""Approved theft form: current project, synthetic isolated DB only."""
import json
from copy import deepcopy
from werkzeug.datastructures import MultiDict
import unittest
import test_fraud_v2 as fraud_fixture
import account_store
from case_answers import load_case_answers
from case_report import build_report
from theft_questionnaire import *

P1={'t_role':['1','2'],'t_q1':'2','t_q2':'2','t_manager':'2','t_q3':'1'}
P2={'t_q4':'1','t_q5':'4','t_when':'4','t_q6':['7']}
P3={'t_q7':['6'],'t_source':'5','t_q9':['7']}
class TheftTests(unittest.TestCase):
    setUp = fraud_fixture.FraudV2Tests.setUp
    def post_theft(self,page,data):
        with self.client.session_transaction() as s:s['csrf_token']='test'
        pairs=[(k,x) for k,v in data.items() for x in (v if isinstance(v,list) else [v])]
        return self.client.post(f'/cases/theft/questions/{page}',data=MultiDict(pairs+[('csrf_token','test')]))
    def stored_theft(self):
        with self.app.app_context(),account_store.database() as db:
            row=db.execute("SELECT pages FROM case_answers WHERE crime='theft'").fetchone()
            return json.loads(row['pages']) if row else {}
    def finish(self,p2=None,p3=None):
        for n,p in enumerate((P1,p2 or P2,p3 or P3),1):self.assertEqual(self.post_theft(n,p).status_code,303)
        self.assertEqual(self.client.get('/cases/theft/summary').status_code,200)
    def test_minimal_and_material_states(self):
        self.finish()
        c=load_case_answers('theft',self.stored_theft())
        self.assertEqual(c.states['t_q7']['state'],'none')
        self.assertEqual(c.states['t_q8a']['state'],'uncollected')
        self.assertEqual(c.states['t_value']['state'],'unanswered')
        self.post_theft(3,{**P3,'t_q7':['7']})
        self.assertEqual(load_case_answers('theft',self.stored_theft()).states['t_q7']['state'],'unknown')
    def test_numeric_conflict_blocks_write(self):
        self.post_theft(1,P1)
        for extra in ({'t_quantity':'2'},{'t_value':'100000'},{'t_quantity':'0'},{'t_value':'-1'}):
            self.assertEqual(self.post_theft(2,{**P2,**extra}).status_code,422)
            self.assertNotIn('2',self.stored_theft())
        self.assertEqual(self.post_theft(2,{**P2,'t_quantity':'1','t_value':'0'}).status_code,303)
    def test_return_recovery_and_mixed(self):
        self.finish({**P2,'t_q6':['4'],'t_b1':'3','t_b2':'5','t_b4':'2'})
        self.assertIn('가져간 사람이 돌려',build_report(self.stored_theft())['timeline'][2][1])
        self.post_theft(2,{**P2,'t_q6':['5'],'t_b2':'6','t_b1':'1'})
        self.assertNotIn('t_b1',self.stored_theft()['2'])
        self.assertIn('직접 회수',build_report(self.stored_theft())['timeline'][2][1])
        self.post_theft(2,{**P2,'t_q6':['4','5'],'t_b2':'1'})
        self.assertNotIn('t_b2',self.stored_theft()['2'])
        self.assertIn('반환·회수 경위 확인',build_report(self.stored_theft())['review'])
    def test_source_and_parent_changes(self):
        self.finish(p3={**P3,'t_source':'1','t_q8a':'3','t_q8b':['1','2']})
        self.post_theft(3,{**P3,'t_q8a':'3','t_q8b':['1']})
        self.assertNotIn('t_q8a',self.stored_theft()['3'])
        self.assertEqual(self.post_theft(1,{**P1,'t_q3':'2','t_p1':'1','t_p2':['1','2'],'t_p3':'1'}).status_code,303)
        self.post_theft(1,P1)
        self.assertNotIn('t_p1',self.stored_theft()['1'])
    def test_exclusive_and_conditional_injection(self):
        self.assertEqual(self.post_theft(1,{**P1,'t_role':['1','7']}).status_code,422)
        self.finish(p3={**P3,'t_q8a':'1','t_q8b':['4']})
        self.assertNotIn('t_q8b',self.stored_theft()['3'])
        self.assertEqual(self.post_theft(3,{**P3,'t_q7':['1','6']}).status_code,422)
        self.post_theft(3,{**P3,'t_q7':['1','5']})
        self.assertTrue(all(m['verified'] is False for m in load_case_answers('theft',self.stored_theft()).materials))
    def test_legacy_exact_archive_and_readonly(self):
        old={'1':{'q1':{'value':'1'},'q2':{'value':'2','other':'과거 원문'},'q3':{'value':'1'}},'2':{'q4':{'value':'1'},'q5':{'value':'1'},'q6':{'value':'1'}},'3':{'q7':{'value':['6']},'q8':{'value':'1'},'q9':{'value':['1']}}}
        raw=json.dumps(old,ensure_ascii=False)
        with self.app.app_context(),account_store.database() as db:db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'theft',raw))
        self.assertEqual(self.client.get('/cases/theft/questions/1').status_code,200)
        self.assertEqual(self.stored_theft(),old)
        self.post_theft(1,P1)
        saved=self.stored_theft()
        self.assertEqual(legacy_pages(saved),old)
        self.assertEqual(saved['1'][RAW_HISTORY_KEY]['value'],raw)
        self.assertNotIn('t_q8a',flatten(saved))
    def test_actor_multiple_roles_and_purpose(self):
        self.assertEqual(self.post_theft(1,{**P1,'t_role':['1','2','3']}).status_code,303)
        self.post_theft(2,P2)
        self.assertEqual(self.post_theft(3,{'t_q7':['6'],'t_q8a':'3','t_q8b':['1','2'],'t_q9':['7']}).status_code,303)
        self.assertNotIn('t_source',self.stored_theft()['3'])
    def test_dates_and_many_scope(self):
        self.post_theft(1,P1)
        self.assertEqual(self.post_theft(2,{**P2,'t_when':'1','t_date':'2026-02-30'}).status_code,422)
        self.assertEqual(self.post_theft(2,{**P2,'t_when':'2','t_month':'2026-11','t_q4':'4','t_q6':['5'],'t_b2':'1','t_b3':'2'}).status_code,303)
        self.assertIn('t_b3',self.stored_theft()['2'])
    def test_guest_csrf_and_other_account_cannot_read_answers(self):
        self.finish()
        guest=self.app.test_client()
        self.assertIn('/login',guest.get('/cases/theft/summary').location)
        self.assertEqual(self.client.post('/cases/theft/questions/1',data=P1).status_code,400)
        with self.app.app_context():
            account_store.create_account('second','hash','second@example.test','male')
            user=account_store.account_for('second')
            token=account_store.create_session(user['id'],user['password_hash'],None,3600)
        guest.set_cookie('court_login',token)
        self.assertIn('/questions/1',guest.get('/cases/theft/summary').location)
        self.assertEqual(self.client.get('/cases/theft/summary').status_code,200)
    def test_back_and_refresh_keep_optional_fields_safe(self):
        self.finish()
        original=deepcopy(self.stored_theft())
        response=self.post_theft(2,{**P2,'action':'refresh'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.stored_theft(),original)
        self.assertEqual(self.post_theft(2,{'action':'back'}).status_code,303)
        self.assertEqual(self.stored_theft()['1'],original['1'])
        self.assertEqual(self.stored_theft()['3'],original['3'])
