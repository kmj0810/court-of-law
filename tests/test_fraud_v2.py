"""Current-project fraud form tests; all cases and accounts are synthetic."""
from copy import deepcopy
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from flask import Flask
from werkzeug.datastructures import MultiDict
import account_store
from auth import configure_auth
from case_answers import load_case_answers
from case_report import build_report
from fraud_questionnaire import VERSION_KEY, HISTORY_KEY
from questionnaire import fields_for, validate
from questionnaire_routes import cases


class Controls(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.controls = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag in ('input', 'textarea'):
            self.controls.append((tag, dict(attrs)))


class FraudV2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='lawcourt-fraud-v2-')
        self.addCleanup(self.temp.cleanup)
        self.app = Flask('fraud-v2-tests', template_folder=str(PROJECT / 'templates'),
                         static_folder=str(PROJECT / 'static'))
        self.app.config.update(TESTING=True, SECRET_KEY='synthetic-only',
                               ACCOUNT_DB=Path(self.temp.name) / 'accounts.sqlite3')
        configure_auth(self.app)
        self.app.register_blueprint(cases)
        self.app.add_url_rule('/', endpoint='landing', view_func=lambda: 'test')
        self.app.add_url_rule('/crimes', endpoint='select_crime', view_func=lambda: 'test')
        with self.app.app_context():
            account_store.initialize()
            account_store.create_account('synthetic', 'synthetic-hash', 'test@example.test', 'male')
            self.user = account_store.account_for('synthetic')
            token = account_store.create_session(self.user['id'], self.user['password_hash'], None, 3600)
        self.client = self.app.test_client()
        self.client.set_cookie('court_login', token)

    def stored(self):
        with self.app.app_context(), account_store.database() as db:
            row = db.execute('SELECT pages FROM case_answers WHERE account_id=? AND crime=?',
                             (self.user['id'], 'fraud')).fetchone()
            return json.loads(row['pages']) if row else {}

    def seed(self, pages):
        with self.app.app_context(), account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?, ?, ?) ON CONFLICT(account_id,crime) DO UPDATE SET pages=excluded.pages',
                       (self.user['id'], 'fraud', json.dumps(pages, ensure_ascii=False)))

    def post(self, page, data, action='next'):
        pairs = []
        for key, value in data.items():
            pairs.extend((key, v) for v in (value if isinstance(value, list) else [value]))
        with self.client.session_transaction() as session:
            session['csrf_token'] = 'synthetic-csrf'
        return self.client.post(f'/cases/fraud/questions/{page}', data=MultiDict(
            pairs + [('csrf_token', 'synthetic-csrf'), ('action', action)]))

    def first(self, **changes):
        data = dict(case_role='1', q1='1', q3='1', q6='1', concern_1=['4'])
        data.update(changes)
        return self.post(1, data)

    def second(self, **changes):
        data = dict(q4='1', event_time='5', q8='1', victim_count='1')
        data.update(changes)
        return self.post(2, data)

    def third(self, **changes):
        data = dict(q7=['7'], recovery='1', settlement='1', no_punishment='1', prior_record='5')
        data.update(changes)
        return self.post(3, data)

    def finish(self):
        self.assertEqual(self.first().status_code, 303)
        self.assertEqual(self.second().status_code, 303)
        self.assertEqual(self.third().status_code, 303)
        response = self.client.get('/cases/fraud/summary')
        self.assertEqual(response.status_code, 200)
        return response

    def old_pages(self):
        return {'1': {'q1': {'value': '5', 'other': '<script>과거 거래</script>'},
                      'q2': {'value': '2'}, 'q3': {'value': '1'}},
                '2': {'q4': {'value': '1'}, 'q5': {'value': '4'},
                      'q6': {'value': '4', 'other': '과거 약속'},
                      'payment': {'value': '과거 결제'}, 'amount': {'value': '1000'}},
                '3': {'q7': {'value': ['5'], 'other': '과거 자료'}, 'q8': {'value': '2'},
                      'q9': {'value': '과거 자유 진술'}}}

    def test_current_source_and_new_form_has_no_prose_controls(self):
        import questionnaire_routes
        self.assertEqual(Path(questionnaire_routes.__file__).resolve().parent, PROJECT)
        self.first(); self.second()
        for page in (1, 2, 3):
            response = self.client.get(f'/cases/fraud/questions/{page}')
            self.assertEqual(response.status_code, 200)
            for tag, attrs in Controls(response.get_data(as_text=True)).controls:
                self.assertNotEqual(tag, 'textarea')
                self.assertFalse(attrs.get('name', '').endswith('_other'))
                if attrs.get('type', 'text') == 'text':
                    self.assertEqual(attrs.get('inputmode'), 'numeric')

    def test_three_pages_save_reload_and_prepare_unverified_context(self):
        self.finish()
        pages = self.stored()
        self.assertEqual(pages['1'][VERSION_KEY]['value'], '2')
        case = load_case_answers('fraud', pages)
        self.assertEqual(case.schema_version, 2)
        self.assertFalse(case.comparison_context['verified'])
        self.assertTrue(case.comparison_context['comparison_scope_supported'])
        self.assertFalse(case.comparison_context['comparison_implemented'])
        self.assertFalse(case.comparison_context['trial_implemented'])

    def test_limited_roles_ignore_finance_and_show_record_only(self):
        for role in ('2', '3', '4', '5'):
            self.seed({})
            self.assertEqual(self.first(case_role=role, q3='1').status_code, 303)
            self.assertEqual(self.second(amount='999', q8='1').status_code, 303)
            self.assertEqual(self.third(recovery='3').status_code, 303)
            case = load_case_answers('fraud', self.stored())
            self.assertIsNone(case.value('q3'))
            self.assertIsNone(case.value('amount'))
            self.assertIsNone(case.value('recovery'))
            self.assertTrue(case.comparison_context['record_only'])
            html = self.client.get('/cases/fraud/summary').get_data(as_text=True)
            self.assertIn('제한 경로의 사건 기록', html)
            self.assertNotIn('검토할 주요 법적 쟁점', html)

    def test_deprecated_choices_and_prose_cannot_be_newly_submitted(self):
        for key, value in (('q1', '5'), ('q6', '4')):
            self.assertEqual(self.first(**{key: value}).status_code, 422)
            self.assertEqual(self.stored(), {})
        self.assertEqual(self.first(q9='새 자유 진술', q1_other='새 기타').status_code, 303)
        self.assertNotIn('q9', self.stored()['1'])
        self.second()
        for old in ('5', '6'):
            self.assertEqual(self.third(q7=[old]).status_code, 422)

    def test_legacy_original_and_prose_survive_upgrade_and_edits(self):
        old = self.old_pages(); self.seed(old)
        html = self.client.get('/cases/fraud/questions/1').get_data(as_text=True)
        self.assertIn('읽기 전용', html)
        self.assertIn('&lt;script&gt;과거 거래&lt;/script&gt;', html)
        self.assertNotIn('<script>과거 거래</script>', html)
        self.assertEqual(self.stored(), old)
        self.assertEqual(self.first().status_code, 303)
        self.assertEqual(self.second().status_code, 303)
        self.assertEqual(self.third(q7=['8']).status_code, 303)
        pages = self.stored()
        self.assertEqual(pages['1'][HISTORY_KEY]['value'], old)
        case = load_case_answers('fraud', pages)
        for key in ('q9', 'payment', 'goods', 'attempt'):
            self.assertIsNone(case.value(key))
        self.assertNotIn('other', case.answers['q6'])
        html = self.client.get('/cases/fraud/summary').get_data(as_text=True)
        self.assertIn('과거 자유 진술', html)
        self.assertIn('과거 자료', html)
        self.first(q1='2', concern_2=['1'], trade_channel='1')
        self.assertEqual(self.stored()['1'][HISTORY_KEY]['value'], old)

    def test_existing_deprecated_selection_can_be_kept_without_prose_input(self):
        old = self.old_pages(); self.seed(old)
        response = self.post(1, {'case_role': '1', 'q3': '1'})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.stored()['1']['q1']['value'], '5')
        self.assertEqual(self.stored()['1']['q6']['value'], '4')
        self.second()
        response = self.third(q7=[])
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.stored()['3']['q7']['value'], ['5'])
        case = load_case_answers('fraud', self.stored())
        self.assertEqual(case.materials[0]['label'], '목격자·기타')
        self.assertIsNone(case.materials[0]['user_note'])

    def test_editing_other_answers_preserves_mixed_historical_evidence(self):
        old = self.old_pages()
        old['3']['q7'] = {'value': ['1', '5'], 'other': '과거 자료'}
        self.seed(old)
        self.first(); self.second()
        self.assertEqual(self.third(q7=['1'], settlement='2').status_code, 303)
        self.assertEqual(self.stored()['3']['q7'], old['3']['q7'])
        self.assertEqual(self.stored()['1'][HISTORY_KEY]['value'], old)

    def test_no_transfer_uses_attempt_time_and_excludes_stale_amounts(self):
        self.finish()
        self.second(amount_status='1', amount='90000')
        self.assertEqual(self.first(q3='4').status_code, 303)
        self.assertEqual(self.second(event_time='3', attempt_when='2').status_code, 303)
        self.assertEqual(self.third().status_code, 303)
        pages = self.stored()
        self.assertEqual(pages['2']['amount']['value'], '90000')
        case = load_case_answers('fraud', pages)
        self.assertIsNone(case.value('amount'))
        self.assertIsNone(case.value('q4'))
        self.assertIsNone(case.value('recovery'))
        self.assertEqual(case.value('attempt_when'), '2')

    def test_none_unknown_legacy_and_missing_are_distinct(self):
        self.first(); self.second()
        self.assertEqual(self.third(q7=[]).status_code, 422)
        for value, state in (('7', 'none'), ('8', 'unknown')):
            self.assertEqual(self.third(q7=[value]).status_code, 303)
            self.assertEqual(load_case_answers('fraud', self.stored()).states['q7']['state'], state)
        old = self.old_pages(); old['3']['q7'] = {'value': ['6']}; self.seed(old)
        self.first(); self.second()
        self.assertEqual(self.third(q7=[]).status_code, 303)
        self.assertEqual(load_case_answers('fraud', self.stored()).states['q7']['state'], 'legacy_none_or_unknown')

    def test_exclusive_evidence_and_multiple_witness_ids(self):
        self.first(); self.second()
        self.assertEqual(self.third(q7=['1', '7']).status_code, 422)
        self.assertEqual(self.third(q7=['1', '2', '9', '10']).status_code, 303)
        case = load_case_answers('fraud', self.stored())
        self.assertEqual([m['choice_id'] for m in case.materials], ['1', '2', '9', '10'])
        self.assertTrue(all(m['verified'] is False for m in case.materials))
        self.assertEqual(self.client.get('/cases/fraud/summary').status_code, 200)

    def test_concern_unknown_is_exclusive_and_not_reported_as_evidence(self):
        response = self.first(concern_1=['1', '9'])
        self.assertEqual(response.status_code, 422)
        self.assertIn('단독 선택 항목은 다른 항목과 함께 선택할 수 없습니다', response.get_data(as_text=True))
        self.assertEqual(self.stored(), {})
        self.assertEqual(self.first(concern_1=['9']).status_code, 303)

    def test_numeric_and_date_constraints_are_enforced_on_server(self):
        self.first()
        for data in (dict(amount_status='1'), dict(amount_status='1', amount='-1'),
                     dict(event_time='1', event_date='2026-02-30'),
                     dict(event_time='2', event_month='2026-13'),
                     dict(victim_count='2', victim_number='1')):
            self.assertEqual(self.second(**data).status_code, 422)
        self.assertEqual(self.second(amount_status='1', amount='0', event_time='1', event_date='2024-02-29').status_code, 303)
        self.assertEqual(self.second(event_time='2', event_month='2026-11').status_code, 303)

    def test_recovery_deposit_and_settlement_are_separate(self):
        self.first(); self.second(victim_count='2', victim_number='3')
        response = self.third(recovery='5', recovery_scope='1', recovery_amount_status='1',
                              recovery_amount='100', deposit_status='1', deposit_amount='200',
                              settlement='3', settlement_scope='2', no_punishment='1',
                              prior_record='2', prior_kind=['1', '3'])
        self.assertEqual(response.status_code, 303)
        case = load_case_answers('fraud', self.stored())
        self.assertEqual(case.value('recovery_amount'), '100')
        self.assertEqual(case.value('deposit_amount'), '200')
        self.assertEqual(case.value('no_punishment'), '1')
        self.assertEqual(case.value('prior_kind'), ['1', '3'])

    def test_only_loan_and_online_goods_prepare_comparison_scope(self):
        self.finish()
        for deal, channel, supported in (('2', '1', True), ('2', '2', True), ('2', '3', False),
                                         ('3', None, False), ('4', None, False), ('6', None, False)):
            data = {'q1': deal, 'concern_' + deal: ['1']}
            if channel:
                data['trade_channel'] = channel
            self.assertEqual(self.first(**data).status_code, 303)
            self.assertEqual(load_case_answers('fraud', self.stored()).comparison_context['comparison_scope_supported'], supported)

    def test_back_refresh_and_get_do_not_erase_answers(self):
        self.finish(); before = deepcopy(self.stored())
        self.assertEqual(self.client.get('/cases/fraud/questions/2').status_code, 200)
        self.assertEqual(self.stored(), before)
        self.assertEqual(self.post(2, {'event_time': '1'}, action='refresh').status_code, 200)
        self.assertEqual(self.stored(), before)
        self.assertEqual(self.post(2, {'q4': '1', 'event_time': '5', 'q8': '2', 'victim_count': '1'}, action='back').status_code, 303)
        self.assertEqual(self.stored()['2']['q8']['value'], '2')

    def test_legacy_relative_time_is_not_assigned_a_new_anchor(self):
        old = self.old_pages(); self.seed(old)
        self.first()
        self.assertEqual(self.second(event_time='3', q5='4').status_code, 303)
        self.assertNotIn('answered_on', self.stored()['2']['q5'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
