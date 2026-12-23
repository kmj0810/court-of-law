import json,unittest
from unittest.mock import patch
from werkzeug.datastructures import MultiDict
import account_store,saved_case_store
import test_fraud_v2 as fixture
from test_unified_cases import sample

class CalendarCompatibilityTests(unittest.TestCase):
    def setUp(self):
        fixture.FraudV2Tests.setUp(self)
        with self.app.app_context(),account_store.database() as db:saved_case_store.migrate_all(db)
    def send(self,url,data):
        with self.client.session_transaction() as s:s['csrf_token']='test'
        pairs=[(key,item) for key,value in data.items() for item in (value if isinstance(value,list) else [value])]
        return self.client.post(url,data=MultiDict(pairs+[('csrf_token','test')]))
    def seed(self,crime):
        pages=sample(crime)
        with self.app.app_context(),account_store.database() as db:
            cid=saved_case_store.create(db,self.user['id'],crime);saved_case_store.save(db,self.user['id'],cid,pages)
        return cid,{k:v['value'] for k,v in pages['2'].items() if not k.startswith('__')}
    def raw(self,cid):
        with self.app.app_context(),account_store.database() as db:return saved_case_store.owned(db,self.user['id'],cid)['pages']
    def test_six_date_inputs_preserve_iso_values_and_reject_invalid_dates(self):
        fields={'fraud':('event_date','event_time'),'theft':('t_date','t_when'),'assault':('a_date',None),'injury':('i_date',None),'intimidation':('h_date',None),'defamation':('d_date',None)}
        for crime,(key,parent) in fields.items():
            with self.subTest(crime=crime):
                cid,data=self.seed(crime)
                if parent:data[parent]='1'
                url=f'/cases/{crime}/questions/2?case_id={cid}&edit=1';html=self.client.get(url).get_data(as_text=True)
                self.assertIn('date-picker.js',html);self.assertIn('date-picker.css',html)
                before=self.raw(cid);response=self.send(url,{**data,key:'2025-02-29','action':'next'})
                self.assertEqual(response.status_code,422);self.assertEqual(self.raw(cid),before)
                response=self.send(url,{**data,key:'2024-02-29','action':'next'})
                self.assertEqual(response.status_code,303,response.get_data(as_text=True)[:100]);self.assertEqual(json.loads(self.raw(cid))['2'][key]['value'],'2024-02-29')
    def test_month_inputs_keep_year_month_without_creating_a_day(self):
        for crime,key,parent in [('fraud','event_month','event_time'),('theft','t_month','t_when')]:
            cid,data=self.seed(crime);data[parent]='2';url=f'/cases/{crime}/questions/2?case_id={cid}&edit=1'
            before=self.raw(cid);self.assertEqual(self.send(url,{**data,key:'2024-13','action':'next'}).status_code,422);self.assertEqual(self.raw(cid),before)
            self.assertEqual(self.send(url,{**data,key:'2024-02','action':'next'}).status_code,303);self.assertEqual(json.loads(self.raw(cid))['2'][key]['value'],'2024-02')
    def test_calendar_resources_do_not_change_other_pages(self):
        for path in ['/login','/register','/cases/home','/cases/saved']:
            html=self.client.get(path).get_data(as_text=True);self.assertNotIn('date-picker.js',html);self.assertNotIn('date-picker.css',html)
