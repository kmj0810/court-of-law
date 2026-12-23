from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile

from deploy.init_demo_db import create_demo_database
from deploy.build_pythonanywhere import build

ROOT = Path(__file__).resolve().parents[1]


class PythonAnywherePreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='lawcourt-pa-')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.db = self.directory / 'demo.sqlite3'

    def config(self):
        path = self.directory / 'pythonanywhere.config.json'
        path.write_text(json.dumps({
            'LAWCOURT_SECRET_KEY': 'synthetic-local-only-key-abcdefghijklmnopqrstuvwxyz',
            'LAWCOURT_ACCOUNT_DB': str(self.db),
            'LAWCOURT_BASE_URL': 'https://qa.pythonanywhere.com',
            'LAWCOURT_ALLOWED_HOSTS': 'qa.pythonanywhere.com',
        }), encoding='utf-8')
        return path

    def run_worker(self, code, config):
        result = subprocess.run([sys.executable, '-c', code, str(config)], cwd=ROOT,
                                capture_output=True, text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_database_has_all_storage_and_no_copied_data(self):
        create_demo_database(self.db)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
            tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            self.assertEqual(len(tables), 7)
            for table in tables:
                self.assertEqual(db.execute('SELECT count(*) FROM ' + table).fetchone()[0], 0)
            self.assertIn('storage_version', [r[1] for r in db.execute('PRAGMA table_info(saved_cases)')])

    def test_creation_refuses_existing_database_without_mutation(self):
        create_demo_database(self.db)
        original = hashlib.sha256(self.db.read_bytes()).digest()
        with self.assertRaises(FileExistsError):
            create_demo_database(self.db)
        self.assertEqual(original, hashlib.sha256(self.db.read_bytes()).digest())

    def test_creation_refuses_project_and_relative_paths(self):
        for destination in ('relative.sqlite3', ROOT / 'instance' / 'never-create.sqlite3'):
            with self.assertRaises(ValueError):
                create_demo_database(destination)
        self.assertFalse((ROOT / 'instance' / 'never-create.sqlite3').exists())

    def test_wsgi_missing_db_fails_without_initializing(self):
        config = self.config()
        self.run_worker('''import sys
from deploy.pythonanywhere_wsgi import load_application
try: load_application(sys.argv[1])
except RuntimeError: pass
else: raise AssertionError('missing DB accepted')
''', config)
        self.assertFalse(self.db.exists())

    def test_wsgi_rejects_incomplete_credentials(self):
        config = self.config()
        settings = json.loads(config.read_text())
        settings['LAWCOURT_GOOGLE_CLIENT_ID'] = 'synthetic-id'
        config.write_text(json.dumps(settings))
        self.run_worker('''import sys
from deploy.pythonanywhere_wsgi import load_application
try: load_application(sys.argv[1])
except ValueError: pass
else: raise AssertionError('partial credentials accepted')
''', config)
        self.assertFalse(self.db.exists())

    def test_secure_wsgi_and_all_cases_survive_worker_restart(self):
        create_demo_database(self.db)
        config = self.config()
        self.run_worker('''import sys,json,re
from pathlib import Path
from deploy.pythonanywhere_wsgi import load_application
app=load_application(sys.argv[1]);assert not app.debug
c=app.test_client();base='https://qa.pythonanywhere.com'
assert c.get('/login',base_url='http://qa.pythonanywhere.com').status_code==400
assert c.get('/login',base_url='http://qa.pythonanywhere.com',headers={'X-Forwarded-Proto':'https'}).status_code==400
assert c.get('/login',base_url='https://evil.example').status_code==400
r=c.get('/register',base_url=base);assert r.status_code==200
token=re.search(r'name="csrf_token" value="([^"]+)"',r.get_data(as_text=True)).group(1)
r=c.post('/register',base_url=base,data={'csrf_token':token,'username':'qa_demo','password':'test-password-1234','confirmation':'test-password-1234','email':'qa@example.test','design':'male'})
assert r.status_code==303
assert 'Secure' in r.headers.get('Set-Cookie','')
assert c.post('/logout',base_url=base).status_code==400
import account_store,saved_case_store
sys.path.insert(0,str(Path.cwd()/'tests'))
from test_unified_cases import sample
from crimes import CRIME_TYPES
with app.app_context(),account_store.database() as db:
 uid=db.execute("SELECT id FROM accounts WHERE username='qa_demo'").fetchone()[0]
 cases={}
 for crime in CRIME_TYPES:
  cid=saved_case_store.create(db,uid,crime);saved_case_store.save(db,uid,cid,sample(crime));cases[crime]=cid
state={'cases':cases,'cookie':c.get_cookie('court_login',domain='qa.pythonanywhere.com').value}
Path(sys.argv[1]).with_suffix('.state').write_text(json.dumps(state))
''', config)
        self.run_worker('''import sys,json
from pathlib import Path
from deploy.pythonanywhere_wsgi import load_application
app=load_application(sys.argv[1]);c=app.test_client();base='https://qa.pythonanywhere.com'
state=json.loads(Path(sys.argv[1]).with_suffix('.state').read_text())
c.set_cookie('court_login',state['cookie'],domain='qa.pythonanywhere.com')
assert c.get('/cases/saved',base_url=base).status_code==200
for crime,cid in state['cases'].items():
 for path in ['questions/1','summary','trial','trial/result']:
  r=c.get(f'/cases/{crime}/{path}?case_id={cid}',base_url=base);assert r.status_code==200,(crime,path,r.status_code)
for path in ['/instance/accounts.sqlite3','/lawcourt-data/demo.sqlite3','/.config/lawcourt/pythonanywhere.config.json']:
 assert c.get(path,base_url=base).status_code==404
assert c.get('/static/images/brand-header.png',base_url=base).status_code==200
assert c.get('/static/ux-final.css',base_url=base).status_code==200
''', config)

    def test_local_archive_excludes_private_paths_and_keeps_assets(self):
        archive = self.directory / 'upload.zip'
        report = build(archive)
        self.assertLess(report['uncompressed_bytes'], 512 * 1024 * 1024)
        with zipfile.ZipFile(archive) as zipped:
            names = zipped.namelist()
            self.assertIn('app.py', names)
            self.assertIn('static/images/brand-header.png', names)
            self.assertIn('deploy/pythonanywhere_wsgi.py', names)
            for name in names:
                self.assertFalse(name.startswith(('instance/', '.venv/', 'tests/', 'backups/')))
                self.assertFalse(name.endswith(('.sqlite3', '.db', '.log', '.env', 'pythonanywhere.config.json')))
            self.assertEqual(zipped.read('static/images/brand-header.png'), (ROOT/'static/images/brand-header.png').read_bytes())
        with self.assertRaises(FileExistsError):
            build(archive)

    def test_concurrent_writes_and_lock_recovery_use_separate_cases(self):
        from concurrent.futures import ThreadPoolExecutor
        import saved_case_store
        create_demo_database(self.db)
        with closing(sqlite3.connect(self.db)) as db, db:
            for name in ('owner1', 'owner2'):
                db.execute("INSERT INTO accounts(username,password_hash,email,courtroom_design) VALUES (?,?,?,'male')", (name,'synthetic-hash',name+'@example.test'))

        def write(number):
            with closing(sqlite3.connect(self.db, timeout=5)) as db, db:
                db.row_factory = sqlite3.Row
                db.execute('PRAGMA foreign_keys=ON')
                owner = number % 2 + 1
                cid = saved_case_store.create(db, owner, 'theft')
                self.assertTrue(saved_case_store.save(db, owner, cid, {'marker': number}))
                return cid

        with ThreadPoolExecutor(max_workers=4) as workers:
            ids = list(workers.map(write, range(12)))
        self.assertEqual(len(set(ids)), 12)
        with closing(sqlite3.connect(self.db)) as holder:
            holder.execute('BEGIN IMMEDIATE')
            with closing(sqlite3.connect(self.db, timeout=.05)) as contender:
                with self.assertRaisesRegex(sqlite3.OperationalError, 'locked'):
                    saved_case_store.create(contender, 1, 'theft')
            holder.rollback()
        self.assertNotIn(write(12), ids)
        with closing(sqlite3.connect(self.db)) as db:
            rows = db.execute('SELECT account_id,pages FROM saved_cases ORDER BY id').fetchall()
            self.assertEqual(len(rows), 13)
            for owner, pages in rows:
                self.assertEqual(owner, json.loads(pages)['marker'] % 2 + 1)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def test_backup_and_restore_preserve_answers_and_deleted_ids(self):
        import saved_case_store
        from backup_database import snapshot
        create_demo_database(self.db)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("INSERT INTO accounts(username,password_hash,email,courtroom_design) VALUES ('qa','synthetic','qa@example.test','male')")
            deleted = saved_case_store.create(db, 1, 'theft')
            saved_case_store.save(db, 1, deleted, {'marker':'erase-me'})
            self.assertTrue(saved_case_store.delete_owned(db, 1, deleted))
            active = saved_case_store.create(db, 1, 'fraud')
            saved_case_store.save(db, 1, active, {'marker':'keep-me'})
        backup = self.directory / 'backup.sqlite3'
        restored = self.directory / 'restored.sqlite3'
        snapshot(self.db, backup)
        snapshot(backup, restored)
        with closing(sqlite3.connect(restored)) as db, db:
            db.row_factory = sqlite3.Row
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertIsNone(saved_case_store.owned(db, 1, deleted))
            self.assertEqual(json.loads(saved_case_store.owned(db, 1, active)['pages']), {'marker':'keep-me'})
            self.assertEqual(saved_case_store.migrate_all(db), 0)
            self.assertGreater(saved_case_store.create(db, 1, 'theft'), active)
