"""Current-project theft trial/result tests with isolated synthetic accounts."""
import json
import unittest
from copy import deepcopy
from itertools import product
import test_fraud_v2 as fixtures
from test_theft_v2 import P1, P2, P3
from theft_questionnaire import merge_page
from theft_trial import build_theft_trial
from theft_result import build_theft_result, load_precedents
import account_store


def pages_for(first=None, second=None, third=None):
    pages = {}
    for number, fields in enumerate((first or P1, second or P2, third or P3), 1):
        answers = {key: {'value': value} for key, value in fields.items()}
        pages = merge_page(pages, number, answers)
    return pages


class TheftTrialTests(unittest.TestCase):
    setUp = fixtures.FraudV2Tests.setUp

    def seed(self, pages):
        with self.app.app_context(), account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?) ON CONFLICT(account_id,crime) DO UPDATE SET pages=excluded.pages',
                       (self.user['id'], 'theft', json.dumps(pages, ensure_ascii=False)))

    def csrf(self):
        with self.client.session_transaction() as session:
            session['csrf_token'] = 'synthetic-csrf'
        return 'synthetic-csrf'

    def complete(self):
        response = self.client.get('/cases/theft/trial')
        hidden = {a['name']: a.get('value') for _, a in fixtures.Controls(response.get_data(as_text=True)).controls
                  if a.get('type') == 'hidden'}
        return self.client.post('/cases/theft/trial/complete', data=hidden)

    def test_full_flow_and_four_outcomes(self):
        self.seed(pages_for())
        html = self.client.get('/cases/theft/summary').get_data(as_text=True)
        self.assertIn('가상재판 시작', html)
        trial = self.client.get('/cases/theft/trial')
        self.assertEqual(trial.status_code, 200)
        self.assertIn('images/pixel-court-male.png', trial.get_data(as_text=True))
        for name in ('엄숙한_판사의_초상.png', '결연한_검사의_초상.png', '진지한_눈빛의_여성_변호사_초상.png'):
            # Static URLs may be URL-encoded by the template.
            from urllib.parse import unquote
            self.assertIn(name, unquote(trial.get_data(as_text=True)))
        self.assertEqual(self.complete().location, '/cases/theft/trial/result')
        html = self.client.get('/cases/theft/trial/result').get_data(as_text=True)
        for label in ('벌금 100만 원', '징역 6개월', '원심 무죄판결 파기환송', '절도 무죄 판단 유지', '다시 재판하도록 돌려보냄', '무죄 확정 아님'):
            self.assertIn(label, html)
        self.assertEqual(html.count('<details '), 3)
        self.assertNotIn('<details open', html)
        for item in load_precedents():
            self.assertIn(item['url'], html)
        self.assertNotIn('2019노4467', html)

    def test_precise_precedent_links_and_omissions(self):
        second = {**P2, 't_q6': ['2', '4'], 't_b1': '4', 't_b2': '2', 't_b4': '2'}
        third = {**P3, 't_source': '1', 't_q8a': '3', 't_q8b': ['1']}
        base = pages_for(second=second, third=third)
        self.assertEqual(build_theft_trial(base)['cited'], ['2012do1132'])
        for change in ({'t_q6': ['2','4','5']}, {'t_b1':'3'}, {'t_b4':'3'}, {'t_q6':['4']}, {'t_q6':['2','3','4']}):
            altered = pages_for(second={**second, **change}, third=third)
            self.assertNotIn('2012do1132', build_theft_trial(altered)['cited'])
        for ownership in ('1','3','5','6'):
            self.assertFalse(build_theft_trial(pages_for(first={**P1,'t_q2':ownership},second=second,third=third))['cited'])
        self.assertFalse(build_theft_trial(pages_for(first={**P1,'t_manager':'7'},second=second,third=third))['cited'])
        original = {**second, 't_b1':'3', 't_u':'1'}
        self.assertEqual(build_theft_trial(pages_for(second=original,third=third))['cited'], ['87do1959'])
        self.assertFalse(build_theft_trial(pages_for(second={**original,'t_u':'5'},third=third))['cited'])

    def test_permission_rights_and_habitual_reference(self):
        first = {**P1, 't_q3':'5', 't_p3':'2'}
        third = {**P3, 't_source':'3', 't_q8a':'3', 't_q8b':['5']}
        trial = build_theft_trial(pages_for(first=first,third=third))
        self.assertEqual(trial['cited'], ['171682'])
        self.assertIn('전해 들었다는 설명', ' '.join(l['text'] for l in trial['lines']))
        self.assertFalse(build_theft_trial(pages_for(first=first,third={**third,'t_source':'4'}))['cited'])
        trial = build_theft_trial(pages_for(third={**P3,'t_q9':['6']}))
        self.assertEqual(trial['cited'], ['128293'])
        self.assertIn('징역 6개월', ' '.join(l['text'] for l in trial['lines']))
        self.assertNotIn('전과가 있습니다', ' '.join(l['text'] for l in trial['lines']))

    def test_permission_storage_not_disposal_authority(self):
        first = {**P1, 't_q3':'2','t_p1':'1','t_p2':['3'],'t_p3':'1'}
        trial = build_theft_trial(pages_for(first=first,second={**P2,'t_q6':['3']}))
        text = ' '.join(l['text'] for l in trial['lines'])
        self.assertIn('판매 권한의 근거로 삼을 수는 없', text)
        self.assertIn('허락한 사람의 권한을 근거', text)
        self.assertFalse(trial['cited'])

    def test_hidden_answers_are_not_trial_facts(self):
        pages = pages_for()
        pages['3'].update(t_q8a={'value':'3'}, t_q8b={'value':['5']})
        pages['2'].update(t_b1={'value':'4'}, t_b4={'value':'2'})
        trial = build_theft_trial(pages)
        self.assertFalse(trial['cited'])
        self.assertNotIn('받을 돈이나 권리를 확보하려 했다는 설명', ' '.join(l['text'] for l in trial['lines']))

    def test_return_recovery_partial_and_unknown(self):
        for actions, expected in ((['5'],'직접 회수'), (['4','5'],'하나의 반환 경위로 합치지'), (['7'],'허락 여부')):
            second = {**P2,'t_q6':actions,'t_b2':'2'}
            text = ' '.join(l['text'] for l in build_theft_trial(pages_for(second=second))['lines'])
            self.assertIn(expected, text)
        second = {**P2,'t_q4':'3','t_q6':['4'],'t_b1':'1','t_b2':'1','t_b3':'2'}
        self.assertIn('일부만 돌아왔다는', ' '.join(l['text'] for l in build_theft_trial(pages_for(second=second))['lines']))
        for value, phrase in ((['6'],'자료가 없다고'), (['7'],'자료 보유 여부는 모른다는')):
            trial=build_theft_trial(pages_for(third={**P3,'t_q7':value}))
            self.assertIn(phrase,' '.join(l['text'] for l in trial['lines']))

    def test_legacy_preserved_and_safe_common_trial(self):
        old={'1':{'q1':{'value':'1'},'q2':{'value':'2'},'q3':{'value':'1'}},'2':{'q4':{'value':'1'},'q5':{'value':'1'},'q6':{'value':'1'}},'3':{'q7':{'value':['6']},'q8':{'value':'1'},'q9':{'value':['1']}}}
        before=deepcopy(old)
        self.seed(old)
        trial=build_theft_trial(old)
        self.assertTrue(trial['legacy'])
        self.assertFalse(trial['cited'])
        self.assertEqual(self.client.get('/cases/theft/trial/result').status_code,200)
        self.assertEqual(old,before)
        with self.app.app_context(), account_store.database() as db:
            self.assertEqual(json.loads(db.execute("SELECT pages FROM case_answers WHERE crime='theft'").fetchone()['pages']),before)
        rows=build_theft_result(old)['cases'][0]['rows']
        self.assertTrue(all(r['status']=='비교 불가' for r in rows))

    def test_saved_result_reentry_and_answer_changes(self):
        self.seed(pages_for())
        self.assertEqual(self.client.get('/cases/theft/trial/result').status_code,200)
        self.assertIn('/cases/theft/trial/result',self.client.get('/cases/saved').get_data(as_text=True))
        with self.app.app_context():
            token=account_store.create_session(self.user['id'],self.user['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        self.assertEqual(self.client.get('/cases/theft/trial/result').status_code,200)
        self.seed(pages_for(second={**P2,'t_q6':['4','5']}))
        html=self.client.get('/cases/theft/trial/result').get_data(as_text=True)
        self.assertIn('반환·회수의 경위',html)
        self.assertFalse(build_theft_trial(pages_for(second={**P2,'t_q6':['4','5']}))['cited'])

    def test_stale_completion_and_csrf(self):
        self.seed(pages_for())
        response=self.client.get('/cases/theft/trial')
        hidden={a['name']:a.get('value') for _,a in fixtures.Controls(response.get_data(as_text=True)).controls if a.get('type')=='hidden'}
        self.assertEqual(self.client.post('/cases/theft/trial/complete',data={}).status_code,400)
        self.seed(pages_for(second={**P2,'t_q6':['5'],'t_b2':'6'}))
        self.assertEqual(self.client.post('/cases/theft/trial/complete',data=hidden).location,'/cases/theft/trial')

    def test_guest_other_owner_and_injected_identifiers(self):
        self.seed(pages_for())
        guest=self.app.test_client()
        for path in ('trial','trial/result'):
            self.assertIn('/login',guest.get('/cases/theft/'+path).location)
        with self.app.app_context():
            account_store.create_account('other','other-hash','other@example.test','female')
            other=account_store.account_for('other')
            token=account_store.create_session(other['id'],other['password_hash'],None,3600)
        guest.set_cookie('court_login',token)
        for path in ('trial','trial/result'):
            self.assertIn('/questions/1',guest.get('/cases/theft/'+path).location)
            self.assertEqual(guest.get('/cases/theft/'+path+'?account_id='+str(self.user['id'])).status_code,400)
            self.assertEqual(guest.get('/cases/theft/'+path+'?case_id=1').status_code,400)
        self.assertEqual(self.client.get('/cases/theft/trial/result').status_code,200)

    def test_comparisons_do_not_invent_missing_facts(self):
        result=build_theft_result(pages_for())
        for item in result['cases']:
            amounts=[r for r in item['rows'] if r['label']=='사건 당시 전체 가치']
            self.assertEqual(amounts[0]['status'],'비교 불가')
        first={**P1,'t_q2':'3'}
        self.assertEqual(build_theft_result(pages_for(first=first))['cases'][0]['rows'][0]['status'],'비교 불가')

    def test_branch_matrix_has_valid_roles_and_safe_endings(self):
        for permission, actions, source in product(('1','2','3','4','5'), (['7'],['2','4'],['5'],['4','5'],['3']), ('1','4','5')):
            first={**P1,'t_q3':permission,'t_p1':'1','t_p2':['3'],'t_p3':'1'}
            second={**P2,'t_q6':actions,'t_b1':'4','t_b2':'2','t_b4':'2'}
            third={**P3,'t_source':source,'t_q8a':'3','t_q8b':['1']}
            trial=build_theft_trial(pages_for(first,second,third))
            self.assertTrue(trial['supported'])
            self.assertTrue(all(l['speaker'] in ('judge','prosecutor','defense') for l in trial['lines']))
            self.assertEqual(trial['lines'][-1]['speaker'],'judge')
            self.assertIn('결과지',trial['lines'][-1]['text'])
            self.assertLessEqual(len(trial['cited']),1)
            if source in ('4','5'):
                self.assertNotIn('87do1959',trial['cited'])

    def test_ambiguous_permission_is_not_a_proven_difference(self):
        for choice in ('3', '4', '5'):
            first={**P1,'t_q3':choice,'t_p1':'1','t_p2':['6'],'t_p3':'1'}
            result=build_theft_result(pages_for(first=first))
            for item in result['cases']:
                row=next(r for r in item['rows'] if r['label']=='허락 여부')
                self.assertEqual(row['status'],'비교 불가')
