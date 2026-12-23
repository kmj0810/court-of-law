"""Real routes and isolated synthetic data; no external services."""
import unittest
from copy import deepcopy
import account_store
import test_fraud_v2 as fixtures


def complete_trial(client):
    trial = client.get('/cases/fraud/trial')
    inputs = {attrs.get('name'): attrs.get('value') for tag, attrs in fixtures.Controls(trial.get_data(as_text=True)).controls if attrs.get('type') == 'hidden'}
    return client.post('/cases/fraud/trial/complete', data=inputs)


class TrialFlowTests(unittest.TestCase):
    setUp = fixtures.FraudV2Tests.setUp
    first = fixtures.FraudV2Tests.first
    second = fixtures.FraudV2Tests.second
    third = fixtures.FraudV2Tests.third
    post = fixtures.FraudV2Tests.post
    stored = fixtures.FraudV2Tests.stored
    seed = fixtures.FraudV2Tests.seed
    finish = fixtures.FraudV2Tests.finish

    def test_summary_is_only_reported_answers(self):
        html = self.finish().get_data(as_text=True)
        for text in ('내 사건 3줄 요약', '약속과 현재 상태', '보유한다고 답한 자료', '전체 답변 보기', '답변 수정', '가상재판 시작'):
            self.assertIn(text, html)
        for text in ('2019노4467', '2012도14516', '2009고단2310', '검토할 주요 법적 쟁점', '형법 제347조', '변호사에게 물어볼 질문', '법원 판단'):
            self.assertNotIn(text, html)

    def test_result_requires_completion_then_survives_reload_and_replay(self):
        self.finish()
        self.assertEqual(self.client.get('/cases/fraud/trial/result').status_code, 303)
        self.assertIn('/trial', self.client.get('/cases/fraud/trial/result').location)
        before = deepcopy(self.stored())
        response = complete_trial(self.client)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.location.endswith('/trial/result'))
        for _ in range(2):
            result = self.client.get(response.location)
            self.assertEqual(result.status_code, 200)
            html = result.get_data(as_text=True)
            for text in ('가상재판 핵심 결론','관련 법률','왜 검토하나요','2019노4467','왜 이런 판단을 했나요','확정 무죄가 아니며','공식 판례 원문','변호사에게 물어볼 질문'):
                self.assertIn(text, html)
        self.client.get('/cases/fraud/trial')
        self.assertEqual(self.client.get(response.location).status_code, 200)
        self.assertEqual(before, self.stored())

    def test_answer_change_requires_new_trial_and_updates_result(self):
        self.finish(); complete_trial(self.client)
        self.second(q8='2'); self.third(recovery='2')
        self.assertEqual(self.client.get('/cases/fraud/trial/result').status_code, 303)
        complete_trial(self.client)
        html = self.client.get('/cases/fraud/trial/result').get_data(as_text=True)
        self.assertIn('일부', html)
        self.assertNotIn('반환이 없다는 사용자 응답', html)

    def test_stale_tab_and_missing_csrf_cannot_complete(self):
        self.finish()
        trial = self.client.get('/cases/fraud/trial')
        inputs = {a.get('name'):a.get('value') for _,a in fixtures.Controls(trial.get_data(as_text=True)).controls if a.get('type')=='hidden'}
        self.assertEqual(self.client.post('/cases/fraud/trial/complete',data={}).status_code,400)
        self.second(q8='4')
        response = self.client.post('/cases/fraud/trial/complete',data=inputs)
        self.assertEqual(response.status_code,303)
        self.assertFalse(response.location.endswith('/trial/result'))
        self.assertEqual(self.client.get('/cases/fraud/trial/result').status_code,303)

    def test_another_login_session_cannot_reuse_completion(self):
        self.finish(); complete_trial(self.client)
        with self.app.app_context():
            token = account_store.create_session(self.user['id'],self.user['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        self.assertEqual(self.client.get('/cases/fraud/trial/result').status_code,303)
        guest=self.app.test_client()
        self.assertIn('/login',guest.get('/cases/fraud/trial/result').location)

    def test_other_account_and_incomplete_answers_have_no_result(self):
        self.finish(); complete_trial(self.client)
        with self.app.app_context():
            account_store.create_account('flow_other','hash','flow@example.test','male')
            other=account_store.account_for('flow_other')
            token=account_store.create_session(other['id'],other['password_hash'],None,3600)
        self.client.set_cookie('court_login',token)
        self.assertIn('/questions/1',self.client.get('/cases/fraud/trial/result').location)

    def test_unsupported_type_keeps_record_and_no_result(self):
        self.finish()
        self.first(q1='2',concern_2=['4'],trade_channel='1');self.second();self.third()
        self.assertEqual(self.client.get('/cases/fraud/summary').status_code,200)
        self.assertTrue(self.client.get('/cases/fraud/trial/result').location.endswith('/summary'))


if __name__=='__main__':
    unittest.main()
