import json,unittest
import account_store,saved_case_store
import test_calendar_compatibility as calendar_fixture
from test_unified_cases import sample

class SurveyNavigationTests(unittest.TestCase):
    setUp=calendar_fixture.CalendarCompatibilityTests.setUp
    send=calendar_fixture.CalendarCompatibilityTests.send
    seed=calendar_fixture.CalendarCompatibilityTests.seed
    raw=calendar_fixture.CalendarCompatibilityTests.raw

    def test_removed_shortcut_rejected_without_saving_and_absent_on_18_pages(self):
        for crime in ('fraud','theft','assault','injury','intimidation','defamation'):
            cid,_=self.seed(crime)
            for page in (1,2,3):
                with self.subTest(crime=crime,page=page):
                    url=f'/cases/{crime}/questions/{page}?case_id={cid}&edit=1'
                    html=self.client.get(url).get_data(as_text=True)
                    self.assertNotIn('저장하고 요약서 보기',html)
                    self.assertNotIn('value="summary"',html)
                    self.assertIn('value="back"',html);self.assertIn('value="next"',html)
                    before=self.raw(cid)
                    self.assertEqual(self.send(url,{'action':'summary'}).status_code,400)
                    self.assertEqual(self.raw(cid),before)

    def test_normal_three_page_completion_still_saves_and_opens_summary(self):
        for crime in ('fraud','theft','assault','injury','intimidation','defamation'):
            with self.subTest(crime=crime):
                with self.app.app_context(),account_store.database() as db:
                    cid=saved_case_store.create(db,self.user['id'],crime)
                for page,data in sample(crime).items():
                    if page not in ('1','2','3'):continue
                    values={k:v['value'] for k,v in data.items() if not k.startswith('__')}
                    response=self.send(f'/cases/{crime}/questions/{page}?case_id={cid}',{**values,'action':'next'})
                    self.assertEqual(response.status_code,303,(crime,page,response.get_data(as_text=True)[:100]))
                self.assertIn('/summary',response.location)
                self.assertIn(f'case_id={cid}',response.location)
                self.assertEqual(self.client.get(response.location).status_code,200)
                self.assertTrue(json.loads(self.raw(cid)))

