"""Create an empty six-crime database at a NEW private path; never copy user data."""
import argparse
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def create_demo_database(destination):
    destination = Path(destination)
    if not destination.is_absolute():
        raise ValueError('An absolute database path is required.')
    destination = destination.resolve()
    if destination.is_relative_to(ROOT):
        raise ValueError('Use a private data directory outside the project.')
    # Reserve the filename before opening SQLite; existing files and aliases fail closed.
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    from flask import Flask
    import account_store
    import saved_case_store

    app = Flask(__name__)
    app.config['ACCOUNT_DB'] = destination
    with app.app_context():
        account_store.initialize()
        with account_store.database() as db:
            saved_case_store.migrate_all(db)
            if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('Database integrity check failed.')
            if db.execute('PRAGMA foreign_key_check').fetchone() is not None:
                raise ValueError('Foreign-key check failed.')
            tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if any(db.execute('SELECT count(*) FROM "' + row[0] + '"').fetchone()[0] for row in tables):
                raise ValueError('The new database must be empty.')
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, help='New absolute path in an existing private directory')
    args = parser.parse_args()
    try:
        create_demo_database(args.db)
    except (OSError, ValueError, sqlite3.Error):
        parser.exit(1, 'Creation stopped. Existing files were not overwritten. Inspect any new file before retrying.\n')
    print('Empty demo database created and checked. No accounts or cases were copied.')
