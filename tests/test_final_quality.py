"""Deployment review regressions; synthetic DBs only."""
import os,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
from security_config import configure_security
from defamation_result import build_defamation_result
from test_defamation import pages_for,P1,P2

class FinalQualityTests(unittest.TestCase):
    def test_conflicting_scope_never_labels_common_or_different(self):
        pages=pages_for(first={**P1,'d_q2':['1','3']},second={**P2,'d_q4':'1'})
        result=build_defamation_result(pages)
        self.assertTrue(all(row['status']=='비교 불가' for item in result['cases'] for row in item['rows']))
        self.assertTrue(all(not item['mentioned'] for item in result['cases']))
    def test_production_rejects_empty_db_without_initializing_it(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'empty.sqlite3';db.touch()
            app=Flask(__name__);app.config.update(ACCOUNT_DB=str(db),ACCOUNT_LINK_ORIGIN='https://example.test')
            with patch.dict(os.environ,{'LAWCOURT_ENV':'production','LAWCOURT_SECRET_KEY':'synthetic-32-character-test-key-only','LAWCOURT_ALLOWED_HOSTS':'example.test'}):
                with self.assertRaises(RuntimeError):configure_security(app)
            self.assertEqual(db.stat().st_size,0)

    def test_unsupported_loan_route_does_not_advertise_removed_summary_analysis(self):
        from test_unified_cases import sample
        from loan_trial import build_loan_trial
        pages=sample('fraud');pages['1']['q1']['value']='2'
        result=build_loan_trial(pages)
        self.assertFalse(result['supported'])
        self.assertNotIn('판례 안내는 요약',result['reason'])
        self.assertIn('입력한 기록',result['reason'])
