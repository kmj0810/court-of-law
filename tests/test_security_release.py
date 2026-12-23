import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
from security_config import configure_security

class ReleaseSecurityTests(unittest.TestCase):
    def app(self):
        app=Flask(__name__);app.config.update(ACCOUNT_LINK_ORIGIN='http://127.0.0.1:5000',ACCOUNT_DB='/missing.sqlite3')
        app.add_url_rule('/',view_func=lambda:'ok')
        return app
    def test_local_security_headers(self):
        app=self.app()
        with patch.dict(os.environ,{'LAWCOURT_ENV':'development'}):configure_security(app)
        r=app.test_client().get('/')
        for header in ('Content-Security-Policy','X-Frame-Options','X-Content-Type-Options','Referrer-Policy'):self.assertIn(header,r.headers)
        self.assertNotIn('Strict-Transport-Security',r.headers)
    def test_production_fail_closed_and_https_hosts(self):
        with patch.dict(os.environ,{'LAWCOURT_ENV':'production','LAWCOURT_SECRET_KEY':'','LAWCOURT_ALLOWED_HOSTS':''}):
            with self.assertRaises(RuntimeError):configure_security(self.app())
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'test.sqlite3';db.touch();app=self.app();app.config.update(ACCOUNT_DB=str(db),ACCOUNT_LINK_ORIGIN='https://example.test')
            import account_store,saved_case_store
            with app.app_context():
                account_store.initialize()
                with account_store.database() as connection:saved_case_store.migrate_all(connection)
            with patch.dict(os.environ,{'LAWCOURT_ENV':'production','LAWCOURT_SECRET_KEY':'synthetic-only-key-with-32-or-more-characters','LAWCOURT_ALLOWED_HOSTS':'example.test'}):configure_security(app)
            self.assertEqual(app.test_client().get('/',base_url='http://example.test').status_code,400)
            self.assertEqual(app.test_client().get('/',base_url='https://evil.test').status_code,400)
            r=app.test_client().get('/',base_url='https://example.test');self.assertEqual(r.status_code,200)
            self.assertIn('Strict-Transport-Security',r.headers);self.assertTrue(app.config['SESSION_COOKIE_SECURE'])

    def test_google_form_redirect_is_allowed_only_on_google_entry_pages(self):
        app=self.app()
        app.add_url_rule('/login',endpoint='auth.login',view_func=lambda:'login')
        app.add_url_rule('/auth/google',endpoint='google_auth.start',view_func=lambda:'redirect',methods=['POST'])
        app.add_url_rule('/register',endpoint='auth.register',view_func=lambda:'register')
        with patch.dict(os.environ,{'LAWCOURT_ENV':'development'}):configure_security(app)
        client=app.test_client()
        for enabled in (False,True):
            app.config['GOOGLE_SIGN_IN']=enabled
            for method,path in [('get','/login'),('post','/auth/google'),('get','/register'),('get','/')]:
                policy=getattr(client,method)(path).headers['Content-Security-Policy']
                allowed=enabled and path in ('/login','/auth/google')
                self.assertEqual('https://accounts.google.com' in policy,allowed)
                self.assertIn("form-action 'self'",policy)
                self.assertIn("script-src 'self'",policy)
                self.assertNotIn('https://*.google.com',policy)
