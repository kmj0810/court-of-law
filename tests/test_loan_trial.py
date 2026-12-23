"""Synthetic-only checks against current project routes and prewritten scenes."""
import unittest
from copy import deepcopy

import account_store
import test_fraud_v2 as fixtures
from loan_trial import build_loan_trial


class LoanTrialTests(unittest.TestCase):
    setUp = fixtures.FraudV2Tests.setUp
    first = fixtures.FraudV2Tests.first
    second = fixtures.FraudV2Tests.second
    third = fixtures.FraudV2Tests.third
    post = fixtures.FraudV2Tests.post
    stored = fixtures.FraudV2Tests.stored

    def complete_case(self, *, performance='1', recovery='1', materials=None):
        self.assertEqual(self.first().status_code, 303)
        self.assertEqual(self.second(q8=performance).status_code, 303)
        self.assertEqual(self.third(recovery=recovery, q7=materials or ['7']).status_code, 303)
        return build_loan_trial(self.stored())

    def text(self, result):
        return '\n'.join(line['text'] for line in result['lines'])

    def test_no_return_and_partial_return_are_distinct(self):
        none = self.complete_case()
        self.assertIn('돌려받은 것이 없다고 답했습니다', self.text(none))
        partial = self.complete_case(performance='2', recovery='2')
        self.assertIn('일부를 실제로 돌려받았다는', self.text(partial))
        self.assertNotIn('돌려받은 것이 없다고 답했습니다', self.text(partial))
        self.assertNotEqual(none['lines'], partial['lines'])

    def test_before_due_never_uses_nonperformance_accusation(self):
        result = self.complete_case(performance='4')
        text = self.text(result)
        self.assertIn('아직 약속 이행 기한 전', text)
        self.assertNotIn('약속이 전혀 이행되지 않았다는', text)
        self.assertNotIn('이미 기한이 지났습니다', text)

    def test_evidence_possession_is_not_verified_content(self):
        result = self.complete_case(materials=['1', '2'])
        text = self.text(result)
        self.assertIn('송금 내역 · 메시지·채팅 기록', text)
        self.assertIn('여러 자료가 서로 일치한다고 미리 가정할 수는 없', text)
        pages = self.stored(); pages['3']['q7'] = {'value': ['8']}
        self.assertIn('자료를 보유하는지 모른다고', self.text(build_loan_trial(pages)))

    def test_conflicting_responses_are_not_silently_rewritten(self):
        self.complete_case()
        self.second(q8='1'); self.third(recovery='2')
        pages = self.stored(); original = deepcopy(pages)
        self.assertIn('같은 범위를 뜻하는지 불분명', self.text(build_loan_trial(pages)))
        self.assertEqual(original, pages)

    def test_scene_order_roles_and_no_defendant_invention(self):
        result = self.complete_case()
        self.assertTrue(result['supported'])
        stages = [line['stage'] for line in result['lines']]
        self.assertEqual(stages, sorted(stages))
        self.assertEqual(set(stages), set(range(6)))
        self.assertEqual({line['speaker'] for line in result['lines']}, {'judge', 'prosecutor', 'defense'})
        for line in result['lines']:
            self.assertNotIn('피고인: 네', line['text'])

    def test_single_material_does_not_invent_multiple_sources(self):
        text = self.text(self.complete_case(materials=['1']))
        self.assertNotIn('여러 자료', text)
        self.assertIn('담기지 않은 내용', text)

    def test_conflict_does_not_first_assert_total_nonperformance(self):
        text = self.text(self.complete_case(performance='1', recovery='2'))
        self.assertNotIn('약속이 전혀 이행되지 않았다는', text)
        self.assertIn('같은 범위를 뜻하는지 불분명', text)
        self.assertIn('일부를 실제로 돌려받았다는', text)

    def test_unknown_and_no_suspicion_do_not_invent_specific_accusation(self):
        self.complete_case()
        for choice in ('9', '10', '11'):
            with self.subTest(choice=choice):
                self.first(concern_1=[choice])
                text = self.text(build_loan_trial(self.stored()))
                self.assertNotIn('검찰이 묻는 건 처음 설명입니다', text)
                self.assertNotIn('상대방은 무엇을 근거로', text)

    def test_answer_combinations_preserve_data_and_due_date_boundary(self):
        self.complete_case()
        base = self.stored()
        for performance in ('1', '2', '3', '4', '5'):
            for recovery in ('1', '2', '3', '4', '5', '6'):
                for concern in ('1', '2', '3', '4', '9', '10'):
                    with self.subTest(performance=performance, recovery=recovery, concern=concern):
                        pages = deepcopy(base)
                        pages['1']['concern_1'] = {'value': [concern]}
                        pages['2']['q8'] = {'value': performance}
                        pages['3']['recovery'] = {'value': recovery}
                        before = deepcopy(pages)
                        result = build_loan_trial(pages)
                        text = self.text(result)
                        self.assertEqual(before, pages)
                        self.assertEqual([x['stage'] for x in result['lines']], sorted(x['stage'] for x in result['lines']))
                        self.assertNotIn('相', text)
                        self.assertNotIn('相手', text)
                        if performance == '4':
                            self.assertNotIn('약속이 전혀 이행되지 않았다는', text)
                            self.assertNotIn('나중에 갚지 못했다는 사정', text)
                        if recovery == '2':
                            self.assertNotIn('돌려받은 것이 없다고 답했습니다', text)

    def test_authenticated_route_summary_link_and_assets(self):
        self.complete_case()
        summary = self.client.get('/cases/fraud/summary').get_data(as_text=True)
        self.assertIn('가상재판 시작', summary)
        trial = self.client.get('/cases/fraud/trial')
        self.assertEqual(trial.status_code, 200)
        html = trial.get_data(as_text=True)
        self.assertIn('pixel-court-male.png', html)
        self.assertIn('trial-data', html)
        before = self.stored()
        self.client.get('/cases/fraud/trial')
        self.assertEqual(before, self.stored())
        with self.app.app_context(), account_store.database() as db:
            db.execute("UPDATE accounts SET courtroom_design='female' WHERE id=?", (self.user['id'],))
        self.assertIn('pixel-court-female.png', self.client.get('/cases/fraud/trial').get_data(as_text=True))

    def test_unsupported_and_other_account_do_not_receive_script(self):
        self.complete_case()
        self.first(q1='2', concern_2=['4'], trade_channel='1')
        self.second(); self.third()
        html = self.client.get('/cases/fraud/trial').get_data(as_text=True)
        self.assertIn('대여금 거래만 지원', html)
        self.assertNotIn('id="trial-data"', html)
        guest = self.app.test_client()
        self.assertIn('/login', guest.get('/cases/fraud/trial').location)
        with self.app.app_context():
            account_store.create_account('second_trial', 'hash', 'other@example.test', 'male')
            other = account_store.account_for('second_trial')
            token = account_store.create_session(other['id'], other['password_hash'], None, 3600)
        guest.set_cookie('court_login', token)
        self.assertIn('/questions/1', guest.get('/cases/fraud/trial').location)

    def test_sparse_and_no_transfer_take_safe_path(self):
        self.complete_case()
        self.first(q3='4', q6='5')
        pages = self.stored()
        result = build_loan_trial(pages)
        self.assertIn('돈이나 물건을 건네지 않았다고', self.text(result))
        self.assertNotIn('돈을 빌려줬다는 진술입니다', self.text(result))
        self.assertNotIn('돌려받은 것이 없다고 답했습니다', self.text(result))
        self.assertIn('구체적인 약속은 없었다고', self.text(result))


    def test_one_precedent_requires_a_relevant_issue_without_a_default(self):
        self.complete_case()
        base = self.stored()
        cases = ((['1'], '230819'), (['2'], '230819'), (['3'], None),
                 (['1', '3'], '230819'), (['4'], '194869'),
                 (['9'], None), (['10'], None), (['11'], None), ([], None))
        for concern, expected in cases:
            with self.subTest(concern=concern):
                pages = deepcopy(base)
                pages['1']['concern_1'] = {'value': concern}
                cited = [line for line in build_loan_trial(pages)['lines'] if 'precedent_id' in line]
                self.assertEqual(len(cited), 2 if expected else 0)
                self.assertEqual({line['precedent_id'] for line in cited}, {expected} if expected else set())
                self.assertLessEqual(max((len(line['text']) for line in cited), default=0), 150)

    def test_precedent_outcomes_and_limits_match_reviewed_catalog(self):
        import json
        from loan_trial import PRECEDENT_EXCHANGES
        catalog = {case['id']: case for case in json.loads((fixtures.PROJECT / 'loan_precedents.json').read_text(encoding='utf-8'))}
        self.assertEqual(set(PRECEDENT_EXCHANGES), set(catalog))
        fine = ' '.join(text for _, text in PRECEDENT_EXCHANGES['230819'])
        self.assertEqual(catalog['230819']['fine_won_by_defendant'], [5000000, 3000000])
        self.assertIn('피고인별 벌금 500만 원·300만 원을 유지', fine)
        self.assertIn('우리 사건의 빈틈이 메워지지는 않습니다', fine)
        prison = ' '.join(text for _, text in PRECEDENT_EXCHANGES['164920'])
        self.assertEqual(catalog['164920']['imprisonment'], '1년')
        self.assertIn('징역 1년을 선고', prison)
        self.assertIn('다른 사건의 확정 전과', prison)
        remand = ' '.join(text for _, text in PRECEDENT_EXCHANGES['194869'])
        self.assertIn('유죄 부분을 파기환송', remand)
        self.assertIn('무죄 확정이 아닙니다', remand)
        for case in catalog.values():
            self.assertEqual(case['verification'], 'official_api_body_verified')

    def test_no_transfer_or_uncertain_transfer_does_not_borrow_conviction(self):
        self.complete_case()
        for transfer in ('2', '4', '5', None):
            pages = deepcopy(self.stored())
            pages['1']['q3'] = {'value': transfer}
            for concern in ('1', '3'):
                pages['1']['concern_1'] = {'value': [concern]}
                self.assertFalse(any('precedent_id' in line for line in build_loan_trial(pages)['lines']))

    def test_citation_does_not_turn_evidence_states_into_verified_content(self):
        self.complete_case()
        for evidence, expected in ((['7'], '보유 자료가 없다고'), (['8'], '자료를 보유하는지 모른다고'), (['6'], '구분되지 않습니다'), (None, '답변은 없군요'), (['1', '2'], '보유한다고 답한 자료')):
            pages = deepcopy(self.stored())
            pages['1']['concern_1'] = {'value': ['1']}
            if evidence is None:
                pages['3'].pop('q7', None)
            else:
                pages['3']['q7'] = {'value': evidence}
            result = build_loan_trial(pages)
            self.assertIn(expected, self.text(result))
            cited = [line for line in result['lines'] if 'precedent_id' in line]
            self.assertIn('그 사건처럼 설명과 자료가 맞물리는지', cited[-1]['text'])
            self.assertNotIn('일치하는 증거', self.text(result))

    def test_citation_matrix_keeps_boundaries_and_does_not_modify_answers(self):
        self.complete_case()
        base = self.stored()
        for transfer in ('1', '3', '4'):
            for performance in ('1', '2', '3', '4', '5'):
                for recovery in ('1', '2', '3', '4', '5', '6'):
                    for concern in ('1', '2', '3', '4', '9', '10'):
                        with self.subTest(transfer=transfer, performance=performance, recovery=recovery, concern=concern):
                            pages = deepcopy(base)
                            pages['1']['q3'] = {'value': transfer}
                            pages['1']['concern_1'] = {'value': [concern]}
                            pages['2']['q8'] = {'value': performance}
                            pages['3']['recovery'] = {'value': recovery}
                            before = deepcopy(pages)
                            result = build_loan_trial(pages)
                            self.assertEqual(pages, before)
                            cited = [line for line in result['lines'] if 'precedent_id' in line]
                            self.assertLessEqual(len(cited), 2)
                            self.assertEqual([line['stage'] for line in result['lines']], sorted(line['stage'] for line in result['lines']))
                            if transfer == '4':
                                self.assertEqual(cited, [])
                            if performance in ('2', '3', '4') or recovery in ('2', '3', '5'):
                                self.assertNotIn('194869', {line['precedent_id'] for line in cited})
                            if concern in ('3', '9', '10'):
                                self.assertEqual(cited, [])
                            if (performance == '1' and recovery in ('2', '3', '5')) or (performance == '3' and recovery in ('1', '2', '5')):
                                self.assertEqual(cited, [])
                            if performance == '4':
                                self.assertNotIn('약속이 전혀 이행되지 않았다는', self.text(result))
                            if recovery == '2':
                                self.assertNotIn('돌려받은 것이 없다고 답했습니다', self.text(result))

    def test_dialogue_leaves_general_notices_on_existing_result_page(self):
        result = self.complete_case()
        text = self.text(result)
        self.assertIn('교육용 가상재판이며 실제 판결은 아닙니다', text)
        for phrase in ('법리 참고이지', '결과가 같다는 뜻은 아닙니다', '입력 범위', '작성자 응답'):
            self.assertNotIn(phrase, text)
        result_page = (fixtures.PROJECT / 'templates/cases/loan-trial-result.html').read_text(encoding='utf-8')
        self.assertIn('실제 유죄·무죄나 예상 처벌을 판단한 결과가 아닙니다', result_page)

    def test_trial_exit_points_to_existing_result_details(self):
        result = self.complete_case()
        self.assertIn('판례의 판단 이유와 실제 선고 결과', result['lines'][-1]['text'])
        self.assertTrue(any('재판 결과지' in item for item in result['summary']))


    def test_partial_return_and_before_due_are_not_remand_selection_grounds(self):
        self.complete_case()
        base = self.stored()
        for concern in (['4'], ['9'], ['10'], []):
            for performance, recovery in (('2', '2'), ('4', '1'), ('4', '2'), ('1', '2'), ('3', '3')):
                pages = deepcopy(base)
                pages['1']['concern_1'] = {'value': concern}
                pages['2']['q8'] = {'value': performance}
                pages['3']['recovery'] = {'value': recovery}
                self.assertFalse(any('precedent_id' in line for line in build_loan_trial(pages)['lines']))

    def test_supreme_reference_is_explicitly_a_legal_distinction_not_a_fact_match(self):
        result = self.complete_case()
        cited = [line for line in result['lines'] if 'precedent_id' in line]
        text = ' '.join(line['text'] for line in cited)
        for phrase in ('반복 거래', '이자 송금', '상대의 자금 사정', '적극적인 기망을 뒷받침할 증거가 부족해', '그 사건의 입증 부족이 곧 이 사건의 입증 부족입니까?'):
            self.assertIn(phrase, text)
        for promise in ('5', '6', '7', None):
            pages = deepcopy(self.stored())
            pages['1']['q6'] = {'value': promise}
            self.assertFalse(any('precedent_id' in line for line in build_loan_trial(pages)['lines']))

    def test_collateral_or_guarantee_does_not_establish_missing_property_rights(self):
        self.complete_case()
        for materials in (['1'], ['3'], ['7'], ['8']):
            pages = deepcopy(self.stored())
            pages['1']['concern_1'] = {'value': ['3']}
            pages['3']['q7'] = {'value': materials}
            result = build_loan_trial(pages)
            self.assertFalse(any('precedent_id' in line for line in result['lines']))
            self.assertNotIn('징역 1년', self.text(result))

    def test_no_allegation_answer_does_not_create_an_allegation(self):
        self.complete_case()
        pages = deepcopy(self.stored())
        pages['1']['concern_1'] = {'value': ['10']}
        result = build_loan_trial(pages)
        self.assertIn('문제 삼는 설명이나 행동은 없다고', self.text(result))
        self.assertNotIn('어떤 설명이 거짓이었다는 것인지', self.text(result))
        self.assertFalse(any('precedent_id' in line for line in result['lines']))

    def test_no_money_transfer_closing_does_not_assume_it_happened(self):
        self.complete_case()
        pages = deepcopy(self.stored())
        pages['1']['q3'] = {'value': '4'}
        pages['1']['concern_1'] = {'value': ['1']}
        closing = [line for line in build_loan_trial(pages)['lines'] if line['stage'] == 4]
        self.assertEqual([line['speaker'] for line in closing], ['judge'])
        self.assertIn('금전 전달은 확인되지 않았습니다', closing[0]['text'])

    def test_specific_explanation_without_a_promise_is_not_declared_a_conflict(self):
        self.complete_case()
        pages = deepcopy(self.stored())
        pages['1']['q6'] = {'value': '5'}
        pages['1']['concern_1'] = {'value': ['1']}
        text = self.text(build_loan_trial(pages))
        self.assertIn('갚을 수 있는 사정에 관한 설명을 문제', text)
        self.assertNotIn('서로 모순', text)


if __name__ == '__main__':
    unittest.main()
