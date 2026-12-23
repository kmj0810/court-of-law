import json
import sqlite3
import unittest
from copy import deepcopy
import test_fraud_v2 as fixture
import account_store
import saved_case_store as store
from crimes import CRIME_TYPES
from importlib import import_module


def sample(crime):
    if crime=='fraud':
        from fraud_questionnaire import merge_page
        data=[dict(case_role='1',q1='1',q3='1',q6='1',concern_1=['4']),dict(q4='1',event_time='5',q8='1',victim_count='1'),dict(q7=['7'],recovery='1',settlement='1',no_punishment='1',prior_record='5')]
        pages={}
        for n,part in enumerate(data,1):pages=merge_page(pages,n,{k:{'value':v} for k,v in part.items()})
        return pages
    if crime=='theft':module=import_module('test_theft_v2')
    else:module=import_module('test_'+crime)
    from questionnaire import fields_for
    from importlib import import_module as im
    mod=im(crime+'_questionnaire');pages={}
    for n,data in enumerate((module.P1,module.P2,module.P3),1):
        pages=mod.merge_page(pages,n,{k:{'value':v} for k,v in data.items()})
    return pages

class UnifiedCasesTests(unittest.TestCase):
    setUp=fixture.FraudV2Tests.setUp
    def send(self,url,data=None):
        from werkzeug.datastructures import MultiDict
        with self.client.session_transaction() as s:s['csrf_token']='test'
        pairs=[(k,x) for k,v in (data or {}).items() for x in (v if isinstance(v,list) else [v])]
        return self.client.post(url,data=MultiDict(pairs+[('csrf_token','test')]))
    def migrate(self):
        with self.app.app_context(),account_store.database() as db:
            return store.migrate_all(db)
    def test_migration_roundtrip_raw_id_history_repeat(self):
        raw={c:json.dumps(sample(c),ensure_ascii=False,indent=3) for c in CRIME_TYPES}
        with self.app.app_context(),account_store.database() as db:
            for c,text in raw.items():db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],c,text))
            store.migrate(db)
            first=dict(db.execute('SELECT * FROM saved_cases').fetchone())
            store.migrate_all(db)
            self.assertEqual(dict(db.execute('SELECT id,account_id,crime,pages,created_at,updated_at,legacy_account_id,deleted_at FROM saved_cases WHERE id=?',(first['id'],)).fetchone()),first)
            for row in store.list_owned(db,self.user['id']):self.assertEqual(row['pages'],raw[row['crime']])
            self.assertEqual(store.migrate_all(db),0)
            self.assertEqual(len(store.list_owned(db,self.user['id'])),6)
            snapshot=list(db.iterdump())
            backup=sqlite3.connect(':memory:')
            # Serialize after transaction commit through a second connection below.
        source=sqlite3.connect(self.app.config['ACCOUNT_DB']);source.backup(backup)
        restored=sqlite3.connect(':memory:');backup.backup(restored)
        self.assertEqual(list(backup.iterdump()),list(restored.iterdump()))
        self.assertEqual(restored.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        source.close();backup.close();restored.close()
    def test_six_crimes_two_cases_update_delete_owner_and_no_recreation(self):
        self.migrate()
        with self.app.app_context(),account_store.database() as db:
            other=db.execute("INSERT INTO accounts(username,password_hash,email,courtroom_design) VALUES ('other_user','hash','other@example.test','male')").lastrowid
        for crime in CRIME_TYPES:
            with self.subTest(crime=crime):
                pages=sample(crime)
                with self.app.app_context(),account_store.database() as db:
                    a=store.create(db,self.user['id'],crime);b=store.create(db,self.user['id'],crime)
                    store.save(db,self.user['id'],a,pages);store.save(db,self.user['id'],b,pages)
                    foreign=store.create(db,other,crime);store.save(db,other,foreign,pages)
                    before=store.owned(db,self.user['id'],a)['pages']
                for path in ('summary','trial','trial/result'):
                    url=f'/cases/{crime}/{path}?case_id={a}'
                    self.assertEqual(self.client.get(url).status_code,200)
                    self.assertEqual(self.client.get(f'/cases/{crime}/{path}?case_id={foreign}').status_code,404)
                    self.assertEqual(self.client.get(f'/cases/{crime}/{path}?case_id={a}&case_id={b}').status_code,400)
                self.assertEqual(self.send(f'/cases/saved/{foreign}/delete',{'confirmation':'delete'}).status_code,404)
                self.assertEqual(self.send(f'/cases/saved/{a}/delete',{'confirmation':'cancel'}).status_code,400)
                with self.app.app_context(),account_store.database() as db:
                    self.assertEqual(store.owned(db,self.user['id'],a)['pages'],before)
                    changed=deepcopy(pages);changed.setdefault('1',{})['test_marker']={'value':'synthetic'}
                    store.save(db,self.user['id'],b,changed)
                    self.assertEqual(store.owned(db,self.user['id'],a)['pages'],before)
                self.assertEqual(self.send(f'/cases/saved/{a}/delete',{'confirmation':'delete'}).status_code,303)
                for path in ('summary','trial','trial/result','questions/1'):
                    self.assertEqual(self.client.get(f'/cases/{crime}/{path}?case_id={a}').status_code,404)
                with self.app.app_context(),account_store.database() as db:
                    store.migrate_all(db)
                    self.assertIsNone(store.owned(db,self.user['id'],a))
                    tomb=db.execute('SELECT * FROM saved_cases WHERE id=?',(a,)).fetchone()
                    self.assertEqual(tomb['pages'],'{}');self.assertIsNotNone(tomb['deleted_at'])
                    self.assertGreater(store.create(db,self.user['id'],crime),a)
                    self.assertIsNotNone(store.owned(db,self.user['id'],b))
                    self.assertIsNotNone(store.owned(db,other,foreign))
    def test_migrated_delete_erases_legacy_per_crime_only(self):
        raw={c:json.dumps(sample(c),ensure_ascii=False) for c in CRIME_TYPES}
        with self.app.app_context(),account_store.database() as db:
            for c,text in raw.items():db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],c,text))
            store.migrate_all(db)
        for crime in CRIME_TYPES:
            with self.app.app_context(),account_store.database() as db:
                record=db.execute('SELECT id FROM saved_cases WHERE crime=? AND account_id=?',(crime,self.user['id'])).fetchone()
                self.assertTrue(store.delete_owned(db,self.user['id'],record['id']))
                self.assertIsNone(db.execute('SELECT pages FROM case_answers WHERE account_id=? AND crime=?',(self.user['id'],crime)).fetchone())
                self.assertEqual(store.migrate_all(db),0)
        with self.app.app_context(),account_store.database() as db:
            self.assertEqual(len(store.list_owned(db,self.user['id'])),0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM saved_cases').fetchone()[0],6)

    def test_actual_edit_routes_change_only_selected_case_and_trial_marker(self):
        self.migrate()
        for crime in CRIME_TYPES:
            pages=sample(crime)
            with self.app.app_context(),account_store.database() as db:
                a=store.create(db,self.user['id'],crime);b=store.create(db,self.user['id'],crime)
                store.save(db,self.user['id'],a,pages);store.save(db,self.user['id'],b,pages)
                original=store.owned(db,self.user['id'],a)['pages']
            if crime=='fraud':
                data={k:v['value'] for k,v in pages['1'].items() if not k.startswith('__')};data['case_role']='2'
            else:
                module=import_module('test_theft_v2' if crime=='theft' else 'test_'+crime)
                data=deepcopy(module.P1)
                role={'theft':'t_role','assault':'a_role','injury':'i_role','intimidation':'h_role','defamation':'d_role'}[crime]
                data[role]='2' if crime!='theft' else ['2']
            response=self.send(f'/cases/{crime}/questions/1?edit=1&case_id={b}',data)
            self.assertEqual(response.status_code,303,(crime,response.get_data(as_text=True)))
            self.assertIn(f'case_id={b}',response.location)
            with self.app.app_context(),account_store.database() as db:
                self.assertEqual(store.owned(db,self.user['id'],a)['pages'],original)
                self.assertNotEqual(store.owned(db,self.user['id'],b)['pages'],original)
