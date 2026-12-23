import unittest
from unittest.mock import patch
import account_store,saved_case_store
import test_fraud_v2 as fixture
from test_unified_cases import sample
from crimes import CRIME_TYPES
class FinalUXTests(unittest.TestCase):
    setUp=fixture.FraudV2Tests.setUp
    def send(self,path,data):
        with self.client.session_transaction() as s:s['csrf_token']='test'
        return self.client.post(path,data={**data,'csrf_token':'test'})
    def register(self,**values):
        data=dict(username='uxnew77',password='abcdefghij12',confirmation='abcdefghij12',email='ux@example.test',design='male')
        with patch('auth.send_link',return_value=False):return self.send('/register',{**data,**values})
    def test_registration_auto_login_and_duplicate_protection(self):
        r=self.register();self.assertEqual(r.status_code,303);self.assertEqual(r.location,'/cases/home');self.assertIsNotNone(self.client.get_cookie('court_login'));self.assertIn('uxnew77',self.client.get('/cases/home').get_data(as_text=True))
        self.send('/logout',{});self.assertEqual(self.register().status_code,409);self.assertIsNone(self.client.get_cookie('court_login'))
        with self.app.app_context(),account_store.database() as db:self.assertEqual(db.execute("select count(*) from accounts where username='uxnew77'").fetchone()[0],1)
    def test_invalid_registration_does_not_login(self):
        self.client.delete_cookie('court_login');self.assertEqual(self.register(username='toolong8').status_code,400);self.assertIsNone(self.client.get_cookie('court_login'))
        with self.app.app_context():self.assertIsNone(account_store.account_for('toolong8'))
    def test_session_rotation_and_logout_csrf(self):
        old=self.client.get_cookie('court_login');self.register();self.assertNotEqual(old.value,self.client.get_cookie('court_login').value)
        self.assertEqual(self.client.post('/logout').status_code,400);self.assertEqual(self.client.get('/cases/home').status_code,200);self.assertEqual(self.send('/logout',{}).status_code,303);self.assertIn('/login',self.client.get('/cases/home').location)
    def test_header_and_login_copy(self):
        for path in ('/cases/home','/cases/saved','/cases/fraud/questions/1'):
            html=self.client.get(path).get_data(as_text=True);self.assertIn('class="account-name"',html);self.assertIn('popovertarget="account-dropdown"',html);self.assertIn('action="/logout"',html);self.assertIn('href="/cases/saved"',html);self.assertNotIn('class="crime-logout"',html)
        html=self.client.get('/login').get_data(as_text=True);self.assertIn('비밀번호를 잊으셨나요?',html);self.assertIn('class="login-forgot"',html);self.assertIn('href="/forgot-password"',html);self.assertIn('>회원가입</button>',self.client.get('/register').get_data(as_text=True))
    def test_all_result_footer_links_keep_case_id(self):
        with self.app.app_context(),account_store.database() as db:
            saved_case_store.migrate_all(db);ids={}
            for crime in CRIME_TYPES:
                cid=saved_case_store.create(db,self.user['id'],crime);saved_case_store.save(db,self.user['id'],cid,sample(crime));ids[crime]=cid
        for crime,cid in ids.items():
            r=self.client.get(f'/cases/{crime}/trial/result?case_id={cid}');self.assertEqual(r.status_code,200);html=r.get_data(as_text=True);self.assertIn('result-navigation',html);self.assertIn(f'/cases/{crime}/summary?case_id={cid}',html);self.assertIn(f'/cases/{crime}/trial?case_id={cid}',html);self.assertIn('저장된 사건 목록 →',html);self.assertIn('result-outcome-card',html)
    def test_record_draft_complete_and_delete_description(self):
        with self.app.app_context(),account_store.database() as db:
            saved_case_store.migrate_all(db);draft=saved_case_store.create(db,self.user['id'],'theft');complete=saved_case_store.create(db,self.user['id'],'fraud');saved_case_store.save(db,self.user['id'],complete,sample('fraud'))
        html=self.client.get('/cases/saved').get_data(as_text=True);self.assertIn('작성 이어가기',html);self.assertNotIn('작성 중인 설문 답변이',html);self.assertNotIn('설문 답변과 결과지가',html);self.assertIn('이 사건을 삭제하시겠습니까?',html);self.assertNotIn('delete-warning-',html);self.assertIn('>취소</button>',html);self.assertIn('>삭제</button>',html);self.assertIn('record-text-action',html);self.assertIn('title="사건 삭제"',html)
        with self.app.app_context(),account_store.database() as db:self.assertIsNotNone(saved_case_store.owned(db,self.user['id'],draft));self.assertIsNotNone(saved_case_store.owned(db,self.user['id'],complete))

