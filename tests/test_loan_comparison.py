"""Current routes, synthetic answers, isolated database; no external API."""
from copy import deepcopy
import unittest

import test_fraud_v2 as fixtures
from answer_fixtures import sample
from loan_comparison import build_loan_comparison


class LoanComparisonTests(unittest.TestCase):
    setUp = fixtures.FraudV2Tests.setUp
    stored = fixtures.FraudV2Tests.stored
    seed = fixtures.FraudV2Tests.seed
    post = fixtures.FraudV2Tests.post
    first = fixtures.FraudV2Tests.first
    second = fixtures.FraudV2Tests.second
    third = fixtures.FraudV2Tests.third
    finish = fixtures.FraudV2Tests.finish
    def result(self):
        return build_loan_comparison(self.stored())

    def row(self, case, label):
        return next(r for r in case['rows'] if r['label'] == label)

    def test_results_arrive_from_actual_form_and_update(self):
        self.first()
        self.second(q4='4', amount_status='1', amount='30000000')
        self.third()
        result = self.result()
        self.assertEqual(len(result['cases']), 3)
        self.assertEqual(self.row(result['cases'][0], '피해 금액·차용금')['status'], '공통점')
        self.second(q4='1', amount_status='1', amount='1000', q8='2')
        self.assertEqual(self.row(self.result()['cases'][0], '피해 금액·차용금')['status'], '차이점')
        self.assertEqual(self.row(self.result()['cases'][0], '약속 이행')['status'], '비교 불가')
        from test_trial_flow import complete_trial
        complete_trial(self.client)
        html = self.client.get('/cases/fraud/trial/result').get_data(as_text=True)
        for text in ['실제 대여금 판례와 비교', '2019노4467', '2012도14516', '2009고단2310', '파기환송', '확정 무죄가 아니며', '5,000,000원 유지', '3,000,000원 유지']:
            self.assertIn(text, html)

    def test_unknowns_never_become_none_or_agreement(self):
        self.first(); self.second(q4='5', victim_count='4', q8='5')
        self.third(q7=['8'], recovery='6', settlement='4', no_punishment='5')
        for case in self.result()['cases']:
            for label in ['피해 금액·차용금', '피해자 수', '피해 회복', '합의', '처벌불원', '증거·판단 근거']:
                self.assertEqual(self.row(case, label)['status'], '비교 불가')

    def test_unknown_court_data_stays_uncomparable_and_immutable(self):
        self.finish()
        pages = self.stored(); before = deepcopy(pages)
        result = build_loan_comparison(pages)
        self.assertEqual(pages, before)
        for case in result['cases'][1:]:
            self.assertEqual(self.row(case, '피해 회복')['status'], '비교 불가')
            self.assertEqual(self.row(case, '합의')['status'], '비교 불가')
        self.assertIn('파기환송', result['cases'][1]['outcome'])
        self.assertIn('확인 불가', result['cases'][1]['finality'])

    def test_no_money_goods_and_other_roles_do_not_show_cases(self):
        self.first(q1='2', concern_2=['4'], trade_channel='1')
        self.second(); self.third()
        self.assertEqual(self.result()['cases'], [])
        self.first(q1='1', q3='4')
        self.assertEqual(self.result()['cases'], [])
        self.first(case_role='2', q1='1')
        self.assertEqual(self.result()['cases'], [])

    def test_legacy_no_inferred_role_and_no_storage_changes(self):
        pages = sample(); before = deepcopy(pages)
        self.assertEqual(build_loan_comparison(pages)['cases'], [])
        self.assertEqual(pages, before)

    def test_deposit_and_no_promise_are_not_false_matches(self):
        self.first(q6='5'); self.second(); self.third(recovery='4')
        case = self.result()['cases'][0]
        self.assertEqual(self.row(case, '약속 이행')['status'], '비교 불가')
        self.assertEqual(self.row(case, '피해 회복')['status'], '비교 불가')


if __name__ == '__main__':
    unittest.main()

