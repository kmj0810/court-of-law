"""Synthetic multi-case route tests; no production DB or external services."""
import json
from copy import deepcopy
from urllib.parse import urlsplit, parse_qs
import unittest
from werkzeug.datastructures import MultiDict
import account_store
import saved_case_store as store
import test_fraud_v2 as fixtures

class SavedCaseTests(unittest.TestCase):
    def setUp(self):
        fixtures.FraudV2Tests.setUp(self)
        with self.app.app_context(),account_store.database() as db: store.migrate(db)
    def send(self,url,data=None):
        with self.client.session_transaction() as state: state['csrf_token']='synthetic-csrf'
        pairs=[('csrf_token','synthetic-csrf')]
        for key,value in (data or {}).items(): pairs.extend((key,v) for v in (value if isinstance(value,list) else [value]))
        return self.client.post(url,data=MultiDict(pairs))
    def new(self):
        response=self.send('/cases/fraud/new');self.assertEqual(response.status_code,303)
        return int(parse_qs(urlsplit(response.location).query)['case_id'][0])
    def fill(self,case,performance='1',recovery='1'):
        answers=[dict(case_role='1',q1='1',q3='1',q6='1',concern_1=['4']),dict(q4='1',event_time='5',q8=performance,victim_count='1'),dict(q7=['7'],recovery=recovery,settlement='1',no_punishment='1',prior_record='5')]
        for page,data in enumerate(answers,1):
            response=self.send(f'/cases/fraud/questions/{page}?case_id={case}',data)
            self.assertEqual(response.status_code,303);self.assertIn(f'case_id={case}',response.location)
    def pages(self,case):
        with self.app.app_context(),account_store.database() as db: return json.loads(store.owned(db,self.user['id'],case)['pages'])
    def test_migration_exact_json_owner_and_idempotence(self):
        raw=json.dumps(fixtures.FraudV2Tests.old_pages(self),ensure_ascii=False,indent=3)
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'fraud',raw))
            self.assertEqual(store.migrate(db),1)
            row=store.list_owned(db,self.user['id'])[0]
            self.assertEqual(row['pages'],raw);self.assertEqual(row['account_id'],self.user['id']);self.assertIsNone(row['created_at'])
            self.assertEqual(store.migrate(db),0);self.assertEqual(store.migrate(db),0)
            self.assertEqual(len(store.list_owned(db,self.user['id'])),1)
            self.assertEqual(db.execute('SELECT pages FROM case_answers').fetchone()[0],raw)
    def test_migrated_prose_is_preserved_when_record_is_upgraded(self):
        old=fixtures.FraudV2Tests.old_pages(self)
        with self.app.app_context(),account_store.database() as db:
            raw=json.dumps(old,ensure_ascii=False)
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'fraud',raw))
            store.migrate(db);case=store.list_owned(db,self.user['id'])[0]['id']
        html=self.client.get(f'/cases/fraud/questions/1?case_id={case}').get_data(as_text=True)
        self.assertIn('&lt;script&gt;과거 거래&lt;/script&gt;',html)
        self.fill(case)
        self.assertEqual(self.pages(case)['1']['__legacy']['value'],old)
        with self.app.app_context(),account_store.database() as db:
            self.assertEqual(db.execute('SELECT pages FROM case_answers').fetchone()[0],raw)

    def test_new_same_crime_and_targeted_edit(self):
        a=self.new();self.fill(a);before=deepcopy(self.pages(a))
        b=self.new();self.fill(b,'2','2');self.assertNotEqual(a,b)
        self.assertEqual(self.pages(a),before);self.assertEqual(self.pages(b)['2']['q8']['value'],'2')
        self.fill(b,'4','1');self.assertEqual(self.pages(a),before)
        with self.app.app_context(),account_store.database() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM case_answers').fetchone()[0],0)
    def test_results_survive_logout_and_new_login_without_trial(self):
        case=self.new();self.fill(case);url=f'/cases/fraud/trial/result?case_id={case}'
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.send('/logout').status_code,303);self.assertIn('/login',self.client.get(url).location)
        with self.app.app_context(): token=account_store.create_session(self.user['id'],self.user['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        self.assertEqual(self.client.get(url).status_code,200);self.assertIn('2019노4467',self.client.get(url).get_data(as_text=True))
    def test_edit_refreshes_result_without_retrial(self):
        case=self.new();self.fill(case);url=f'/cases/fraud/trial/result?case_id={case}'
        self.assertIn('반환이 없다는 사용자 응답',self.client.get(url).get_data(as_text=True))
        self.fill(case,'2','2');html=self.client.get(url).get_data(as_text=True)
        self.assertIn('일부 또는 실제 반환',html);self.assertNotIn('반환이 없다는 사용자 응답',html)
    def test_empty_list_and_incomplete_record(self):
        self.assertIn('저장된 사건이 없습니다',self.client.get('/cases/saved').get_data(as_text=True))
        case=self.new();self.assertIn('작성 이어가기',self.client.get('/cases/saved').get_data(as_text=True))
        self.assertIn('/questions/1',self.client.get(f'/cases/fraud/trial/result?case_id={case}').location)
    def test_cross_account_all_read_and_write_routes_denied(self):
        case=self.new();self.fill(case);before=self.pages(case)
        with self.app.app_context():
            account_store.create_account('second_saved','hash','other@example.test','female');other=account_store.account_for('second_saved')
            token=account_store.create_session(other['id'],other['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        for path in ('questions/1','summary','trial','trial/result'):self.assertEqual(self.client.get(f'/cases/fraud/{path}?case_id={case}').status_code,404)
        self.assertEqual(self.send(f'/cases/fraud/questions/1?case_id={case}',{'q1':'2'}).status_code,404)
        self.assertEqual(self.send(f'/cases/fraud/trial/complete?case_id={case}').status_code,404)
        self.assertNotIn(f'사기 사건 #{case}',self.client.get('/cases/saved').get_data(as_text=True));self.assertEqual(self.pages(case),before)
    def test_case_id_in_form_summary_edit_trial_and_legacy_bookmark(self):
        case=self.new();self.fill(case)
        for path in ('questions/1','summary','trial','trial/result'):self.assertIn(f'case_id={case}',self.client.get(f'/cases/fraud/{path}?case_id={case}').get_data(as_text=True))
        self.assertEqual(self.client.get('/cases/fraud/questions/1').location,'/cases/saved')
    def test_invalid_or_duplicate_id_cannot_fall_back(self):
        case=self.new();self.fill(case)
        for value in ('x','-1','9999999999999999999999',f'{case}&case_id={case}'):
            self.assertEqual(self.client.get('/cases/fraud/summary?case_id='+value).status_code,400)
        self.assertEqual(self.client.get('/cases/fraud/summary?case_id=999999').status_code,404)
    def test_new_requires_csrf_get_does_not_create(self):
        self.assertEqual(self.client.get('/cases/fraud/new').status_code,405);self.assertEqual(self.client.post('/cases/fraud/new').status_code,400)
        with self.app.app_context(),account_store.database() as db:self.assertEqual(len(store.list_owned(db,self.user['id'])),0)
    def test_remigration_preserves_edited_import_and_legacy(self):
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'fraud','{}'));store.migrate(db);case=store.list_owned(db,self.user['id'])[0]['id']
        self.fill(case);before=self.pages(case)
        with self.app.app_context(),account_store.database() as db:
            self.assertEqual(store.migrate(db),0);self.assertEqual(db.execute('SELECT pages FROM case_answers').fetchone()[0],'{}')
        self.assertEqual(self.pages(case),before)

if __name__=='__main__':unittest.main()
