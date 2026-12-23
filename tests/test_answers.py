"""Default tests always import this checkout, never historical staged modules."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from werkzeug.datastructures import MultiDict
import case_answers
import case_report
import fraud_analysis
import questionnaire
from answer_schema import FRAUD_OPTIONS, check_fraud_choices
from answer_fixtures import fraud_cases, other_cases, sample
from case_answers import load_case_answers
from consultation_common import active_answers
from fraud_analysis import analyze_fraud_answers
from fraud_consultation import build_fraud_consultation
from questionnaire import Field, fields_for, validate
from questionnaire_content import QUESTIONNAIRES


def digest(data):
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(text.encode()).hexdigest()


class AnswerContractTests(unittest.TestCase):
    def test_modules_are_from_current_project(self):
        for module in (case_answers, case_report, fraud_analysis, questionnaire):
            self.assertEqual(Path(module.__file__).resolve().parent, PROJECT)

    def test_all_fraud_outputs_match_before_refactor(self):
        baseline = json.loads((Path(__file__).parent / 'baseline.json').read_text())
        actual = [digest((case_report.build_report('fraud', p), build_fraud_consultation(p)))
                  for p in fraud_cases()]
        self.assertEqual(actual, baseline['fraud'])

    def test_other_five_outputs_and_all_questions_are_unchanged(self):
        baseline = json.loads((Path(__file__).parent / 'baseline.json').read_text())
        self.assertEqual([digest((c, case_report.build_report(c, p))) for c, p in other_cases()],
                         baseline['other'])
        self.assertEqual(digest(QUESTIONNAIRES), baseline['questionnaires'])

    def test_accidental_choice_reordering_and_removal_fail(self):
        for key, options in FRAUD_OPTIONS.items():
            check_fraud_choices(key, options)
            with self.assertRaises(ValueError):
                check_fraud_choices(key, options[::-1])
            with self.assertRaises(ValueError):
                check_fraud_choices(key, options[:-1])

    def test_new_legacy_and_partial_submission_policies(self):
        fresh = next(f for f in fields_for('fraud', 3, {}) if f.key == 'q7')
        previous = next(f for f in fields_for('fraud', 3, {'q7': {'value': ['6']}}) if f.key == 'q7')
        self.assertIn('q7', validate([fresh], MultiDict([('q7', '6')]))[1])
        self.assertEqual(validate([previous], MultiDict([('q7', '6')]))[1], {})
        self.assertIn('q7', validate([fresh], MultiDict())[1])
        self.assertEqual(validate([fresh], MultiDict(), partial=True), ({}, {}))
        p = sample(); p['3']['q7'] = {'value': ['6']}
        self.assertEqual(load_case_answers('fraud', p).states['q7']['state'], 'legacy_none_or_unknown')

    def test_stored_other_may_be_partial_but_new_other_requires_note(self):
        field = fields_for('fraud', 1, {})[0]
        self.assertIn('q1', validate([field], MultiDict([('q1', '5')]))[1])
        self.assertEqual(validate([field], MultiDict([('q1', '5')]), partial=True)[1], {})
        p = sample(); p['1']['q1'] = {'value': '5'}
        self.assertEqual(active_answers('fraud', p)['1']['q1'], {'value': '5'})

    def test_exclusive_and_duplicate_choices_fail_both_policies(self):
        field = next(f for f in fields_for('fraud', 3, {}) if f.key == 'q7')
        for values in (['1', '7'], ['1', '8'], ['1', '1'], ['9']):
            self.assertIn('q7', validate([field], MultiDict([('q7', v) for v in values]))[1])
            p = sample(); p['3']['q7'] = {'value': values}
            with self.assertRaises(ValueError):
                load_case_answers('fraud', p)

    def test_numeric_limits_are_shared_and_zero_is_preserved(self):
        field = Field('amount', '금액', numeric=True, limit=15)
        for value in ('-1', '1.5', '1,000', '1' * 16):
            self.assertIn('amount', validate([field], MultiDict([('amount', value)]))[1])
            p = sample(); p['2']['amount'] = {'value': value}
            with self.assertRaises(ValueError):
                load_case_answers('fraud', p)
        self.assertEqual(validate([field], MultiDict([('amount', '0')]))[0]['amount']['value'], '0')

    def test_original_pages_are_detached_and_inactive_values_not_used(self):
        p = sample()
        p['1']['q3']['value'] = '4'
        before = deepcopy(p)
        case = load_case_answers('fraud', p)
        self.assertIsNone(case.value('amount'))
        self.assertNotIn('amount', case.answers)
        case.pages['1']['q1']['value'] = '2'
        self.assertEqual(p, before)

    def test_material_identity_and_unknown_states_are_preserved(self):
        for selection, state in ((['6'], 'legacy_none_or_unknown'), (['7'], 'none'),
                                 (['8'], 'unknown'), (None, 'unanswered')):
            p = sample()
            if selection is not None:
                p['3']['q7'] = {'value': selection}
            case = load_case_answers('fraud', p)
            self.assertEqual(case.states['q7']['state'], state)
            self.assertEqual(case.materials, [])
        p = sample(); p['3']['q7'] = {'value': ['2', '5'], 'other': '가상 자료'}
        case = load_case_answers('fraud', p)
        self.assertEqual([m['choice_id'] for m in case.materials], ['2', '5'])
        self.assertEqual([m['user_note'] for m in case.materials], [None, '가상 자료'])
        self.assertTrue(all(m['verified'] is False for m in case.materials))

    def test_analysis_never_imports_report_or_flask(self):
        tree = ast.parse(Path(fraud_analysis.__file__).read_text(encoding='utf-8'))
        imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertTrue(imports.isdisjoint({'case_report', 'flask', 'fraud_consultation'}))
        result = analyze_fraud_answers(load_case_answers('fraud', sample()))
        self.assertNotIn('summary', result)
        self.assertIn('issues', result)
        with self.assertRaises(ValueError):
            analyze_fraud_answers(load_case_answers(*next(other_cases())))

    def test_presentation_composition_preserves_existing_result_contract(self):
        p = sample(); p['3']['q7'] = {'value': ['1', '2']}
        before = deepcopy(p)
        report = case_report.build_report('fraud', p)
        result = build_fraud_consultation(p, report=report)
        self.assertEqual(report, case_report.build_report('fraud', p))
        self.assertEqual(result, build_fraud_consultation(p))
        self.assertEqual(result['summary']['title'], report['title'])
        self.assertEqual(p, before)


if __name__ == '__main__':
    print('Test target:', PROJECT)
    unittest.main(verbosity=2)
