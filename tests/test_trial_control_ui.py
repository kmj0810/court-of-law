import re,unittest
import account_store,saved_case_store
import test_fraud_v2 as fixture
from test_unified_cases import sample
from crimes import CRIME_TYPES

class TrialControlUITests(unittest.TestCase):
    def setUp(self):
        fixture.FraudV2Tests.setUp(self)
        self.ids={}
        with self.app.app_context(),account_store.database() as db:
            saved_case_store.migrate_all(db)
            for crime in CRIME_TYPES:
                cid=saved_case_store.create(db,self.user['id'],crime)
                saved_case_store.save(db,self.user['id'],cid,sample(crime));self.ids[crime]=cid

    def test_six_trials_show_only_arrow_icons_with_accessible_names(self):
        for crime,cid in self.ids.items():
            response=self.client.get(f'/cases/{crime}/trial?case_id={cid}')
            self.assertEqual(response.status_code,200)
            html=response.get_data(as_text=True)
            for control,label,shortcut in [('previous','이전 대사','ArrowLeft'),('next','다음 대사','Space')]:
                button=re.search(r'<button[^>]*id="trial-'+control+r'"[^>]*>(.*?)</button>',html,re.S)
                self.assertIsNotNone(button,crime)
                self.assertIn(f'aria-label="{label}"',button.group(0));self.assertIn(f'aria-keyshortcuts="{shortcut}"',button.group(0))
                self.assertIn('<svg',button.group(1));self.assertEqual(re.sub(r'<[^>]+>','',button.group(1)).strip(),'')

    def test_all_summary_trial_links_keep_case_id_and_scale_icon(self):
        for crime,cid in self.ids.items():
            response=self.client.get(f'/cases/{crime}/summary?case_id={cid}')
            self.assertEqual(response.status_code,200)
            html=response.get_data(as_text=True)
            link=re.search(r'<a[^>]*class="ui-button ui-primary trial-launch"[^>]*>(.*?)</a>',html,re.S)
            self.assertIsNotNone(link,crime);self.assertIn('<svg',link.group(1));self.assertIn('가상재판 시작',link.group(1));self.assertIn(f'case_id={cid}',link.group(0))
