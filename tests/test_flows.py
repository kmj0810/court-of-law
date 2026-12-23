"""Exercise current Flask routes with an isolated DB and no external requests."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from flask import Flask
from werkzeug.security import generate_password_hash
from werkzeug.datastructures import MultiDict
import account_store
from auth import configure_auth, PASSWORD_METHOD
from questionnaire_routes import cases
from questionnaire import fields_for
from crimes import CRIME_TYPES
from answer_fixtures import sample


class CurrentProjectFlows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='lawcourt-answer-tests-')
        cls.app = Flask('answer-tests', template_folder=str(PROJECT / 'templates'))
        cls.app.config.update(TESTING=True, SECRET_KEY='synthetic-only-test-key',
                              ACCOUNT_DB=Path(cls.temp.name) / 'test.sqlite3',
                              ACCOUNT_LINK_ORIGIN='http://127.0.0.1:5000')
        configure_auth(cls.app)
        cls.app.register_blueprint(cases)
        cls.app.add_url_rule('/', endpoint='landing', view_func=lambda: 'test landing')
        cls.app.add_url_rule('/crimes', endpoint='select_crime', view_func=lambda: 'test choices')
        with cls.app.app_context():
            account_store.initialize()
            password_hash = generate_password_hash('synthetic-password-123', method=PASSWORD_METHOD)
            account_store.create_account('first_test', password_hash, 'first@example.test', 'male')
            account_store.create_account('other_test', password_hash, 'other@example.test', 'female')
            cls.user = account_store.account_for('first_test')
            other = account_store.account_for('other_test')
            cls.other_token = account_store.create_session(other['id'], password_hash, None, 3600)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.client = self.app.test_client()
        with self.app.app_context(), account_store.database() as db:
            db.execute('DELETE FROM case_answers')
        with self.app.app_context():
            token = account_store.create_session(self.user['id'], self.user['password_hash'], None, 3600)
        self.client.set_cookie('court_login', token)

    def post(self, url, pairs):
        with self.client.session_transaction() as session:
            session['csrf_token'] = 'synthetic-csrf'
        return self.client.post(url, data=MultiDict([*pairs, ('csrf_token', 'synthetic-csrf')]))

    def store(self, crime, pages):
        with self.app.app_context(), account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?, ?, ?)',
                       (self.user['id'], crime, json.dumps(pages, ensure_ascii=False)))

    def test_other_five_crimes_complete_save_reload(self):
        for crime in CRIME_TYPES:
            if crime == "fraud":
                continue
            for page in range(1, 4):
                self.assertEqual(self.client.get(f'/cases/{crime}/questions/{page}').status_code, 200)
                pairs = []
                if crime == 'theft':
                    from test_theft_v2 import P1, P2, P3
                    data = (P1, P2, P3)[page-1]
                    pairs = [(key, item) for key, value in data.items() for item in (value if isinstance(value, list) else [value])]
                if crime == 'assault':
                    from test_assault import P1, P2, P3
                    data = (P1, P2, P3)[page-1]
                    pairs = [(key, item) for key, value in data.items() for item in (value if isinstance(value, list) else [value])]
                if crime == 'injury':
                    from test_injury import P1, P2, P3
                    data = (P1, P2, P3)[page-1]
                    pairs = [(key, item) for key, value in data.items() for item in (value if isinstance(value, list) else [value])]
                if crime == 'intimidation':
                    from test_intimidation import P1, P2, P3
                    data = (P1, P2, P3)[page-1]
                    pairs = [(key, item) for key, value in data.items() for item in (value if isinstance(value, list) else [value])]
                if crime == 'defamation':
                    from test_defamation import P1, P2, P3
                    data = (P1, P2, P3)[page-1]
                    pairs = [(key,item) for key,value in data.items() for item in (value if isinstance(value,list) else [value])]
                for field in ([] if crime in ('theft', 'assault', 'injury', 'intimidation', 'defamation') else fields_for(crime, page, {"q3": {"value": "1"}})):
                    if field.options:
                        pairs.append((field.key, '1'))
                response = self.post(f'/cases/{crime}/questions/{page}', pairs)
                self.assertEqual(response.status_code, 303)
            summary = self.client.get(f'/cases/{crime}/summary')
            self.assertEqual(summary.status_code, 200)
            html = summary.get_data(as_text=True)
            self.assertEqual('검토할 주요 법적 쟁점' in html, crime == 'fraud')

    def test_saved_legacy_none_unknown_and_missing_stay_distinct(self):
        for selection, text in ((['6'], '통합 응답'), (['7'], '자료가 없다고'),
                                (['8'], '보유 여부를 모른다고')):
            p = sample(); p['3']['q7'] = {'value': selection}
            with self.app.app_context(), account_store.database() as db:
                db.execute('DELETE FROM case_answers')
            self.store('fraud', p)
            response = self.client.get('/cases/fraud/summary')
            self.assertEqual(response.status_code, 200)
            self.assertIn(text, response.get_data(as_text=True))
            with self.app.app_context(), account_store.database() as db:
                saved = json.loads(db.execute('SELECT pages FROM case_answers').fetchone()['pages'])
            self.assertEqual(saved, p)
        p = sample()
        with self.app.app_context(), account_store.database() as db:
            db.execute('DELETE FROM case_answers')
        self.store('fraud', p)
        response = self.client.get('/cases/fraud/summary')
        self.assertEqual(response.status_code, 303)
        self.assertIn('/questions/3', response.location)

    def test_nonlogin_other_account_and_csrf_are_blocked(self):
        self.store('fraud', sample())
        guest = self.app.test_client()
        self.assertIn('/login', guest.get('/cases/fraud/summary').location)
        guest.set_cookie('court_login', self.other_token)
        self.assertIn('/questions/1', guest.get('/cases/fraud/summary').location)
        self.assertEqual(self.client.post('/cases/fraud/questions/1',
                         data={'q1': '1', 'q2': '2', 'q3': '1'}).status_code, 400)

    def test_multiple_material_notes_remain_escaped_and_separate(self):
        p = sample(); p['3']['q7'] = {'value': ['1', '2', '5'], 'other': '<script>가상</script>'}
        self.store('fraud', p)
        html = self.client.get('/cases/fraud/summary').get_data(as_text=True)
        self.assertIn('송금 내역', html)
        self.assertIn('메시지·채팅 기록', html)
        self.assertIn('&lt;script&gt;가상&lt;/script&gt;', html)
        self.assertNotIn('<script>가상</script>', html)

    def test_register_verify_login_reset_and_logout_without_real_mail(self):
        username = 'regtest'
        with patch('mail_delivery.configured', return_value=True), patch('mail_delivery.send_account_link') as mail:
            response = self.post('/register', [('username', username), ('email', 'register@example.test'),
                    ('design', 'male'), ('password', 'synthetic-password-123'),
                    ('confirmation', 'synthetic-password-123')])
            self.assertEqual(response.status_code, 303)
            verify_token = mail.call_args.args[2].split('#', 1)[1].split()[0]
            self.assertEqual(self.post('/verify-email', [('token', verify_token)]).status_code, 303)
            self.assertEqual(self.post('/verify-email', [('token', verify_token)]).status_code, 400)
            response = self.post('/login', [('username', username), ('password', 'synthetic-password-123')])
            self.assertEqual(response.status_code, 303)
            self.assertIn('/cases/home', response.location)
            self.assertEqual(self.client.get('/cases/fraud/questions/1').status_code, 200)
            self.assertEqual(self.post('/forgot-password', [('username', username),
                             ('email', 'register@example.test')]).status_code, 200)
            reset_token = mail.call_args.args[2].split('#', 1)[1].split()[0]
            old_cookie = self.client.get_cookie('court_login').value
            reset_pairs = [('token', reset_token), ('password', 'new-synthetic-password-123'),
                           ('confirmation', 'new-synthetic-password-123')]
            self.assertEqual(self.post('/reset-password', reset_pairs).status_code, 303)
            with self.app.app_context():
                self.assertIsNone(account_store.active_session(old_cookie))
            self.assertEqual(self.post('/reset-password', reset_pairs).status_code, 400)
            self.assertEqual(self.post('/login', [('username', username),
                             ('password', 'synthetic-password-123')]).status_code, 401)
            self.assertEqual(self.post('/login', [('username', username),
                             ('password', 'new-synthetic-password-123')]).status_code, 303)
            self.assertEqual(self.post('/logout', []).status_code, 303)
            self.assertIn('/login', self.client.get('/cases/fraud/questions/1').location)


if __name__ == '__main__':
    unittest.main(verbosity=2)
