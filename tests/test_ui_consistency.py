"""Current-project UI contracts; synthetic records and credentials only."""
import re
import json
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
import account_store
import saved_case_store
from auth import valid_new_password, PASSWORD_RULES
from question_presentation import display_map
from importlib import import_module
import test_fraud_v2 as fixture
from test_unified_cases import sample
from crimes import CRIME_TYPES


class PasswordPolicyTests(unittest.TestCase):
    def test_new_password_boundaries_and_categories(self):
        for value in ('abcdefghij12','abcdefghijk!','12345678901!','Abcdefghij1!','가나다abcdefgh1'):
            with self.subTest(value=value): self.assertTrue(valid_new_password(value))
        for value in ('abcdefghi12','abcdefghijkl','123456789012','!!!!!!!!!!!!','abcdefghijk ','가나다라마바사아자차카타','a1' * 65):
            with self.subTest(value=value): self.assertFalse(valid_new_password(value))
        self.assertTrue(valid_new_password('a1' * 64))


class UIContractsTests(unittest.TestCase):
    setUp = fixture.FraudV2Tests.setUp

    def send(self, url, data):
        with self.client.session_transaction() as session: session['csrf_token'] = 'test'
        return self.client.post(url, data={**data, 'csrf_token':'test'})

    def test_registration_and_reset_share_rule_and_existing_password_still_works(self):
        data = dict(username='newuser', email='ui@example.test', design='male', password='abcdefghij12', confirmation='abcdefghij12')
        with patch('auth.send_link', return_value=False):
            invalid = self.send('/register', {**data,'password':'abcdefghijkl','confirmation':'abcdefghijkl'})
            self.assertEqual(invalid.status_code,400)
            self.assertIn(PASSWORD_RULES,invalid.get_data(as_text=True))
            self.assertEqual(self.send('/register',data).status_code,303)
        with self.app.app_context():
            user = account_store.account_for('newuser')
            with account_store.database() as db: db.execute('UPDATE accounts SET email_verified_at=1 WHERE id=?',(user['id'],))
            token = account_store.issue_link(user['id'],'reset',1800)
            account_store.create_account('ui_legacy',generate_password_hash('oldpass'),'old@example.test','male')
        self.assertEqual(self.send('/reset-password',dict(token=token,password='abcdefghijkl',confirmation='abcdefghijkl')).status_code,400)
        self.assertEqual(self.send('/reset-password',dict(token=token,password='abcdefghij12',confirmation='different12!')).status_code,400)
        self.assertEqual(self.send('/reset-password',dict(token=token,password='12345678901!',confirmation='12345678901!')).status_code,303)
        self.assertEqual(self.send('/login',dict(username='ui_legacy',password='oldpass')).status_code,303)

    def test_all_eighteen_pages_keep_keys_order_and_display_stable_numbers(self):
        with self.app.app_context(), account_store.database() as db:
            saved_case_store.migrate_all(db)
            ids={}
            for crime in CRIME_TYPES:
                cid=saved_case_store.create(db,self.user['id'],crime)
                saved_case_store.save(db,self.user['id'],cid,sample(crime));ids[crime]=cid
        for crime,cid in ids.items():
            mapping=display_map(crime)
            mains=[x['number'] for x in mapping.values() if not x['parent']]
            self.assertEqual(mains,[f'{n:02d}' for n in range(1,len(mains)+1)])
            self.assertEqual(len({x['number'] for x in mapping.values()}),len(mapping))
            for key,item in mapping.items():
                self.assertNotRegex(item['label'],r'^(Q\d|[RMSPBU]\d* ·)')
                if item['parent']: self.assertTrue(item['number'].startswith(mapping[item['parent']]['number']+'-'))
            for page in (1,2,3):
                with self.subTest(crime=crime,page=page):
                    response=self.client.get(f'/cases/{crime}/questions/{page}?edit=1&case_id={cid}')
                    self.assertEqual(response.status_code,200)
                    html=response.get_data(as_text=True)
                    rows=re.findall(r'data-question-key="([^"]+)" data-question-number="([^"]+)"',html)
                    fields=[f for (f,) in import_module(crime+'_questionnaire').groups_for(page,{},include_conditional=True)]
                    self.assertEqual([k for k,n in rows],[f.key for f in fields])
                    self.assertEqual([n for k,n in rows],[mapping[f.key]['number'] for f in fields])
                    self.assertIn('class="brand-home" href="/cases/home"',html)
                    self.assertIn('ui-common.css',html);self.assertIn('ui-common.js',html)
            for path in ('summary','trial','trial/result'):
                html=self.client.get(f'/cases/{crime}/{path}?case_id={cid}').get_data(as_text=True)
                self.assertIn('class="brand-home" href="/cases/home"',html)
                if path=='summary':
                    self.assertRegex(html,r'class="ui-button ui-primary trial-launch"')
                    self.assertIn('가상재판 시작',html)

    def test_invalid_post_keeps_saved_baseline_and_original_record(self):
        pages=sample('fraud')
        with self.app.app_context(),account_store.database() as db:
            saved_case_store.migrate_all(db)
            cid=saved_case_store.create(db,self.user['id'],'fraud')
            saved_case_store.save(db,self.user['id'],cid,pages)
            original=saved_case_store.owned(db,self.user['id'],cid)['pages']
        response=self.send(f'/cases/fraud/questions/1?edit=1&case_id={cid}',dict(case_role='1',q1='2',q3='1',q6='3'))
        self.assertEqual(response.status_code,422)
        html=response.get_data(as_text=True)
        snapshot=json.loads(re.search(r'id="survey-saved-answers">(.*?)</script>',html,re.S).group(1))
        self.assertEqual(snapshot['q1']['value'],'1')
        self.assertEqual(snapshot['q6']['value'],'1')
        with self.app.app_context(),account_store.database() as db:
            self.assertEqual(saved_case_store.owned(db,self.user['id'],cid)['pages'],original)
