"""Deletion tests use temporary DBs and synthetic accounts only."""
import json
import unittest
import account_store
import saved_case_store as store
import test_saved_cases as fixtures

class CaseDeletionTests(unittest.TestCase):
    setUp = fixtures.SavedCaseTests.setUp
    send = fixtures.SavedCaseTests.send
    new = fixtures.SavedCaseTests.new
    fill = fixtures.SavedCaseTests.fill
    pages = fixtures.SavedCaseTests.pages

    def erase(self, case, **extra):
        return self.send(f'/cases/saved/{case}/delete', {'confirmation':'delete', **extra})

    def test_selected_case_only_and_id_not_reused(self):
        first = self.new(); self.fill(first)
        second = self.new(); self.fill(second, '2', '2')
        before = self.pages(first)
        self.assertEqual(self.erase(second).status_code, 303)
        self.assertEqual(self.pages(first), before)
        with self.app.app_context(), account_store.database() as db:
            row = db.execute('SELECT * FROM saved_cases WHERE id=?',(second,)).fetchone()
            self.assertEqual(row['pages'], '{}')
            self.assertIsNotNone(row['deleted_at'])
            self.assertIsNone(row['created_at']); self.assertIsNone(row['updated_at'])
            self.assertIsNone(store.owned(db,self.user['id'],second))
            self.assertFalse(store.save(db,self.user['id'],second,{'unsafe':'value'}))
        self.assertGreater(self.new(), second)
        self.assertEqual(self.erase(second).status_code,404)

    def test_result_details_and_portrait_assets_remain_available(self):
        from html.parser import HTMLParser
        class Disclosures(HTMLParser):
            def __init__(self):
                super().__init__(); self.depth=0; self.sources_inside=[]; self.story_inside=[]
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='details': self.depth+=1
                if tag=='a' and 'loan-source' in attrs.get('class','') and 'precSeq=' in attrs.get('href',''): self.sources_inside.append(self.depth>0)
                if tag=='p' and attrs.get('class')=='loan-story':self.story_inside.append(self.depth>0)
            def handle_endtag(self,tag):
                if tag=='details':self.depth-=1
        case=self.new();self.fill(case)
        result=self.client.get(f'/cases/fraud/trial/result?case_id={case}')
        parser=Disclosures();parser.feed(result.get_data(as_text=True))
        self.assertEqual(parser.sources_inside,[True,True,True])
        self.assertEqual(parser.story_inside,[True,True,True])
        html=self.client.get(f'/cases/fraud/trial?case_id={case}').get_data(as_text=True)
        self.assertIn('id="trial-portrait"',html)
        self.assertIn('pixel-court-male.png',html)

    def test_cancel_get_missing_confirmation_and_csrf_do_not_delete(self):
        case=self.new();self.fill(case);before=self.pages(case)
        self.assertEqual(self.client.get('/cases/saved').status_code,200)
        self.assertEqual(self.client.get(f'/cases/saved/{case}/delete').status_code,405)
        self.assertEqual(self.send(f'/cases/saved/{case}/delete').status_code,400)
        self.assertEqual(self.client.post(f'/cases/saved/{case}/delete',data={'confirmation':'delete'}).status_code,400)
        self.assertEqual(self.pages(case),before)

    def test_deleted_routes_and_relogin_do_not_restore(self):
        case=self.new();self.fill(case);self.assertEqual(self.erase(case).status_code,303)
        for path in ('summary','questions/1','trial','trial/result'):
            self.assertEqual(self.client.get(f'/cases/fraud/{path}?case_id={case}').status_code,404)
        self.assertEqual(self.send(f'/cases/fraud/questions/1?case_id={case}',{'q1':'1'}).status_code,404)
        self.assertEqual(self.send(f'/cases/fraud/trial/complete?case_id={case}').status_code,404)
        guest=self.app.test_client()
        self.assertIn('/login',guest.get(f'/cases/fraud/summary?case_id={case}').location)
        with self.app.app_context():
            token=account_store.create_session(self.user['id'],self.user['password_hash'],None,3600)
        guest.set_cookie('court_login',token)
        self.assertEqual(guest.get(f'/cases/fraud/trial/result?case_id={case}').status_code,404)
        with self.app.app_context(),account_store.database() as db:
            self.assertEqual(store.migrate(db),0)
            self.assertIsNone(store.owned(db,self.user['id'],case))

    def test_other_owner_cannot_delete_or_discover(self):
        case=self.new();self.fill(case);before=self.pages(case)
        with self.app.app_context():
            account_store.create_account('deletion_other','hash','other@example.test','male')
            other=account_store.account_for('deletion_other')
            token=account_store.create_session(other['id'],'hash',None,3600)
        guest=self.app.test_client();guest.set_cookie('court_login',token)
        with guest.session_transaction() as state:state['csrf_token']='other-csrf'
        response=guest.post(f'/cases/saved/{case}/delete',data={'csrf_token':'other-csrf','confirmation':'delete'})
        self.assertEqual(response.status_code,404);self.assertEqual(self.pages(case),before)

    def test_migrated_original_erased_and_repeated_migration_blocked(self):
        raw=json.dumps({'1':{'q1':{'value':'1'}}},ensure_ascii=False)
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'fraud',raw))
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'theft','{}'))
            store.migrate(db);case=store.list_owned(db,self.user['id'])[0]['id']
        self.assertEqual(self.erase(case).status_code,303)
        with self.app.app_context(),account_store.database() as db:
            self.assertIsNone(db.execute("SELECT * FROM case_answers WHERE crime='fraud'").fetchone())
            self.assertIsNotNone(db.execute("SELECT * FROM case_answers WHERE crime='theft'").fetchone())
            self.assertEqual(store.migrate(db),0)
            self.assertEqual(store.list_owned(db,self.user['id']),[])
            # Even a stale import source cannot resurrect the reserved migration key.
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'fraud',raw))
            self.assertEqual(store.migrate(db),0)
            self.assertEqual(store.list_owned(db,self.user['id']),[])

    def test_unmatched_legacy_source_aborts_without_erasing_anything(self):
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'fraud','{}'))
            store.migrate(db);case=store.list_owned(db,self.user['id'])[0]['id']
            db.execute("UPDATE saved_cases SET pages=? WHERE id=?", ('{\"1\":{}}',case))
        before=self.pages(case)
        self.assertEqual(self.erase(case).status_code,409)
        self.assertEqual(self.pages(case),before)
        with self.app.app_context(),account_store.database() as db:
            self.assertEqual(db.execute('SELECT pages FROM case_answers').fetchone()[0],'{}')

    def test_archived_legacy_source_is_erased_with_selected_case(self):
        from fraud_questionnaire import merge_page
        old={'1':{'q1':{'value':'1'}}}
        with self.app.app_context(),account_store.database() as db:
            db.execute('INSERT INTO case_answers VALUES (?,?,?)',(self.user['id'],'fraud',json.dumps(old)))
            store.migrate(db);case=store.list_owned(db,self.user['id'])[0]['id']
            store.save(db,self.user['id'],case,merge_page(old,1,{'case_role':{'value':'1'}}))
        self.assertEqual(self.erase(case).status_code,303)
        with self.app.app_context(),account_store.database() as db:
            self.assertIsNone(db.execute('SELECT pages FROM case_answers').fetchone())

if __name__=='__main__':unittest.main()
