"""Explicit migration utility. No default DB and no automatic migration at startup."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

from saved_case_store import migrate, migrate_all


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--all-crimes', action='store_true', help='Apply the explicitly approved six-crime storage migration.')
    args = parser.parse_args()
    source = args.db.resolve(strict=True)
    backup = args.backup.resolve()
    if backup.exists() or source == backup:
        parser.error('Choose a new backup file; existing files are never overwritten.')
    with closing(sqlite3.connect(source.as_uri() + '?mode=rw', uri=True)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('Database integrity check failed; migration not started.')
        with closing(sqlite3.connect(backup)) as copy:
            db.backup(copy)
            if copy.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise RuntimeError('Backup integrity check failed; migration not started.')
        with db:
            db.execute('BEGIN IMMEDIATE')
            count = migrate_all(db) if args.all_crimes else migrate(db)
            if db.execute('PRAGMA foreign_key_check').fetchall():
                raise RuntimeError('Foreign key check failed; migration rolled back.')
        print('Migration complete. Imported cases:', count)


if __name__ == '__main__':
    main()
