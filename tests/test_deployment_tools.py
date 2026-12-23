from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from flask import Flask
import account_store
import saved_case_store
from backup_database import snapshot
from deployment_check import check


class DeploymentToolsTests(unittest.TestCase):
    def test_backup_restore_preserves_raw_and_cannot_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); source = root / "source.sqlite3"
            raw = '{"unicode": "한글", "legacy": [1, null]}'
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE records(id INTEGER PRIMARY KEY, content TEXT)")
                db.execute("INSERT INTO records VALUES(1, ?)", (raw,))
                db.commit()
            backup = snapshot(source, root / "backup.sqlite3")
            restored = snapshot(backup, root / "restored.sqlite3")
            with closing(sqlite3.connect(restored)) as db:
                self.assertEqual(db.execute("SELECT content FROM records").fetchone()[0], raw)
            before = source.read_bytes()
            with self.assertRaises(FileExistsError): snapshot(source, source)
            with self.assertRaises(FileExistsError): snapshot(source, backup)
            self.assertEqual(source.read_bytes(), before)

    def test_missing_source_never_creates_database(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "missing.sqlite3"
            destination = Path(folder) / "backup.sqlite3"
            with self.assertRaises(FileNotFoundError): snapshot(source, destination)
            self.assertFalse(source.exists()); self.assertFalse(destination.exists())

    def test_preflight_reads_existing_database_without_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            dbpath = Path(folder) / "test.sqlite3"
            app = Flask(__name__); app.config['ACCOUNT_DB'] = dbpath
            with app.app_context():
                account_store.initialize()
                with account_store.database() as db: saved_case_store.migrate_all(db)
            before = dbpath.read_bytes()
            env = dict(LAWCOURT_ENV='production', LAWCOURT_SECRET_KEY='synthetic-preflight-test-key-32-characters', LAWCOURT_ACCOUNT_DB=str(dbpath), LAWCOURT_BASE_URL='https://example.test', LAWCOURT_ALLOWED_HOSTS='example.test')
            with patch.dict(os.environ, env, clear=True):
                result = check()
            self.assertTrue(result['production_settings_and_database'])
            self.assertFalse(result['mail_credentials_present'])
            self.assertFalse(result['external_delivery_and_https_verified'])
            self.assertEqual(dbpath.read_bytes(), before)
