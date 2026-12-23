import re
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
import account_store
from auth import username_error, PASSWORD_RULES
import test_fraud_v2 as fixture


class AuthInputTests(unittest.TestCase):
    def setUp(self):
        fixture.FraudV2Tests.setUp(self)
        self.app.config["ACCOUNT_LINK_ORIGIN"] = "https://example.test"

    def send(self,path,data):
        with self.client.session_transaction() as session: session['csrf_token']='test'
        return self.client.post(path,data={**data,'csrf_token':'test'})

    def register(self,**override):
        data=dict(username='newuser',password='abcdefghij12',confirmation='abcdefghij12',email='new@example.test',design='male')
        with patch('auth.send_link',return_value=False):return self.send('/register',{**data,**override})

    def error(self,response,name):
        html=response.get_data(as_text=True)
        match=re.search(r'id="'+name+r'-error".*?<span data-error-text>(.*?)</span>',html,re.S)
        self.assertIsNotNone(match)
        return match.group(1)

    def old_account(self):
        with self.app.app_context():
            account_store.create_account('legacy_long_user',generate_password_hash('Old-password-123'),'old@example.test','male')
            account=account_store.account_for('legacy_long_user')
            with account_store.database() as db:db.execute('UPDATE accounts SET email_verified_at=1 WHERE id=?',(account['id'],))
            return account

    def test_four_seven_allowed_eight_rejected_without_truncation(self):
        for username in ('four','seven77'):
            self.assertEqual(self.register(username=username).status_code,303)
        response=self.register(username='eight888')
        self.assertEqual(response.status_code,400)
        self.assertEqual(self.error(response,'username'),'아이디는 최대 7자까지 입력할 수 있습니다.')
        self.assertIn('value="eight888"',response.get_data(as_text=True))
        with self.app.app_context():self.assertIsNone(account_store.account_for('eight88'))

    def test_username_minimum_charset_and_required(self):
        for username,message in [('', '아이디를 입력해 주세요.'),('abc','아이디는 4자 이상 입력해 주세요.'),('a-bc','영문·숫자·밑줄만 사용할 수 있습니다.'),('한글이름','영문·숫자·밑줄만 사용할 수 있습니다.')]:
            self.assertEqual(self.error(self.register(username=username),'username'),message)
        self.assertEqual(username_error('Ab_1',registration=True),'')
        self.assertEqual(username_error('legacy_long_user'),'')

    def test_duplicate_check_and_register_return_field_error(self):
        with self.app.app_context():account_store.create_account('taken','unused-hash','test@example.test','male')
        self.assertEqual(self.send('/register/check-username',dict(username='taken')).json['available'],False)
        self.assertEqual(self.send('/register/check-username',dict(username='free777')).json['available'],True)
        self.assertEqual(self.send('/register/check-username',dict(username='eight888')).status_code,400)
        response=self.register(username='taken')
        self.assertEqual(response.status_code,409)
        self.assertEqual(self.error(response,'username'),'이미 사용 중인 아이디입니다.')

    def test_password_cases_and_confirmation(self):
        for password in ('abcdefghijk','abcdefghijkl','123456789012'):
            response=self.register(password=password,confirmation=password)
            self.assertEqual(response.status_code,400)
            self.assertEqual(self.error(response,'password'),PASSWORD_RULES)
        for name,password in [('letter1','abcdefghij12'),('speci12','abcdefghijk!'),('digits1','12345678901!')]:
            self.assertEqual(self.register(username=name,password=password,confirmation=password).status_code,303)
        response=self.register(confirmation='different123!')
        self.assertEqual(self.error(response,'confirmation'),'비밀번호가 일치하지 않습니다.')

    def test_empty_and_email_errors_link_to_inputs(self):
        response=self.send('/register',{})
        self.assertEqual(response.status_code,400)
        for name in ('username','password','confirmation','email','design'):self.assertTrue(self.error(response,name))
        response=self.register(email='bad@address')
        self.assertEqual(self.error(response,'email'),'이메일 주소 형식을 확인해 주세요.')
        self.assertIn('aria-describedby="email-error"',response.get_data(as_text=True))
        self.assertNotIn('value="abcdefghij12"',response.get_data(as_text=True))

    def test_existing_long_username_login_and_recovery_remain_supported(self):
        self.old_account()
        self.assertEqual(self.send('/login',dict(username='legacy_long_user',password='Old-password-123')).status_code,303)
        with patch('mail_delivery.configured',return_value=True),patch('mail_delivery.send_account_link'):
            response=self.send('/forgot-password',dict(username='legacy_long_user',email='old@example.test'))
            unknown=self.send('/forgot-password',dict(username='unknown_long_user',email='other@example.test'))
        self.assertEqual(response.status_code,200);self.assertEqual(unknown.status_code,200)
        notice='입력 정보가 일치하고 발송이 가능하면 메일을 받을 수 있습니다.'
        self.assertIn(notice,response.get_data(as_text=True));self.assertIn(notice,unknown.get_data(as_text=True))

    def test_login_mismatch_is_generic_and_recovery_syntax_is_inline(self):
        self.old_account()
        for username in ('legacy_long_user','unknown_user'):
            response=self.send('/login',dict(username=username,password='wrong-password'))
            self.assertEqual(response.status_code,401)
            self.assertEqual(self.error(response,'password'),'아이디 또는 비밀번호를 다시 확인해 주세요.')
        response=self.send('/forgot-password',dict(username='',email='invalid'))
        self.assertEqual(self.error(response,'username'),'아이디를 입력해 주세요.')
        self.assertEqual(self.error(response,'email'),'이메일 주소 형식을 확인해 주세요.')

    def test_reset_field_errors_preserve_token_then_valid_reset(self):
        account=self.old_account()
        with self.app.app_context():token=account_store.issue_link(account['id'],'reset',1800)
        response=self.send('/reset-password',dict(token=token,password='short1!',confirmation='short1!'))
        self.assertEqual(response.status_code,400);self.assertEqual(self.error(response,'password'),PASSWORD_RULES)
        response=self.send('/reset-password',dict(token=token,password='abcdefghij12',confirmation='different12!'))
        self.assertEqual(self.error(response,'confirmation'),'비밀번호가 일치하지 않습니다.')
        self.assertEqual(self.send('/reset-password',dict(token=token,password='abcdefghij12',confirmation='abcdefghij12')).status_code,303)
        self.assertEqual(self.send('/login',dict(username='legacy_long_user',password='abcdefghij12')).status_code,303)

    def test_templates_use_inline_feedback_and_no_static_length_rules(self):
        for url in ('/login','/register','/forgot-password','/reset-password'):
            html=self.client.get(url).get_data(as_text=True)
            self.assertIn('novalidate',html);self.assertIn('auth-input.css',html)
            self.assertNotIn('id="password-rules"',html);self.assertNotIn('id="username-help"',html)
        html=self.client.get('/register').get_data(as_text=True)
        self.assertIn('maxlength="20"',html);self.assertIn('data-username-max="7"',html)
        self.assertIn('aria-label="비밀번호 표시"',html);self.assertIn('aria-label="비밀번호 확인 표시"',html)
        self.assertNotIn('auth-input.css',self.client.get('/cases/home').get_data(as_text=True))
