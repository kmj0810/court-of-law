"""Owned case storage with explicit, backup-first six-crime migration."""
import json
from datetime import datetime, timezone


def available(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='saved_cases'").fetchone() is not None


def migrate(db):
    """Run explicitly after a backup; caller owns the transaction and approval."""
    if unified(db):
        return migrate_all(db)
    db.execute('''CREATE TABLE IF NOT EXISTS saved_cases (
        id INTEGER PRIMARY KEY,
        account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        crime TEXT NOT NULL CHECK (crime = 'fraud'),
        pages TEXT NOT NULL,
        created_at TEXT,
        updated_at TEXT,
        legacy_account_id INTEGER UNIQUE,
        CHECK (legacy_account_id IS NULL OR legacy_account_id = account_id)
    )''')
    if 'deleted_at' not in {row[1] for row in db.execute('PRAGMA table_info(saved_cases)')}:
        db.execute('ALTER TABLE saved_cases ADD COLUMN deleted_at TEXT')
    db.execute('CREATE INDEX IF NOT EXISTS saved_cases_account ON saved_cases(account_id, id)')
    result = db.execute('''INSERT INTO saved_cases
        (account_id, crime, pages, legacy_account_id)
        SELECT account_id, crime, pages, account_id FROM case_answers WHERE crime = 'fraud'
        ON CONFLICT(legacy_account_id) DO NOTHING''')
    return result.rowcount


def create(db, account_id, crime="fraud"):
    from crimes import CRIME_TYPES
    if crime not in CRIME_TYPES or (crime != "fraud" and not unified(db)):
        raise ValueError("지원하지 않는 사건 저장 유형입니다.")
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    return db.execute('''INSERT INTO saved_cases (account_id, crime, pages, created_at, updated_at)
        VALUES (?, ?, '{}', ?, ?)''', (account_id, crime, now, now)).lastrowid


def owned(db, account_id, case_id):
    return db.execute('SELECT * FROM saved_cases WHERE id=? AND account_id=? AND deleted_at IS NULL',
                      (case_id, account_id)).fetchone()


def save(db, account_id, case_id, pages):
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    return db.execute('''UPDATE saved_cases SET pages=?, updated_at=?
        WHERE id=? AND account_id=? AND deleted_at IS NULL''',
        (json.dumps(pages, ensure_ascii=False), now, case_id, account_id)).rowcount == 1


def list_owned(db, account_id):
    return db.execute('SELECT * FROM saved_cases WHERE account_id=? AND deleted_at IS NULL ORDER BY id DESC',
                      (account_id,)).fetchall()


def delete_owned(db, account_id, case_id):
    """Erase content but reserve the ID and migration key to prevent resurrection."""
    record = owned(db, account_id, case_id)
    if record is None:
        return False
    db.execute('PRAGMA secure_delete = ON')
    if record['legacy_account_id'] is not None:
        from importlib import import_module
        legacy_pages = import_module(record['crime']+'_questionnaire').legacy_pages
        old = db.execute("SELECT pages FROM case_answers WHERE account_id=? AND crime=?",
                         (record['legacy_account_id'],record['crime'])).fetchone()
        if old is not None:
            pages = json.loads(record['pages'])
            if json.loads(old['pages']) not in (pages, legacy_pages(pages)):
                raise ValueError('이전 원본과 선택한 사건의 연결을 확인할 수 없어 삭제하지 않았습니다.')
            db.execute("DELETE FROM case_answers WHERE account_id=? AND crime=? AND pages=?",
                       (account_id,record['crime'],old['pages']))
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    return db.execute("""UPDATE saved_cases
        SET pages='{}', created_at=NULL, updated_at=NULL, deleted_at=?
        WHERE id=? AND account_id=? AND deleted_at IS NULL""",
        (now, case_id, account_id)).rowcount == 1


def unified(db):
    return available(db) and 'storage_version' in {row[1] for row in db.execute('PRAGMA table_info(saved_cases)')}


def migrate_all(db):
    """Explicit transaction only after verified backup; preserve original JSON bytes and IDs."""
    if not available(db):
        migrate(db)
    if not unified(db):
        db.execute("""CREATE TABLE saved_cases_all (
            id INTEGER PRIMARY KEY,
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            crime TEXT NOT NULL CHECK(crime IN ('fraud','theft','assault','injury','intimidation','defamation')),
            pages TEXT NOT NULL, created_at TEXT, updated_at TEXT,
            legacy_account_id INTEGER,
            deleted_at TEXT,
            storage_version INTEGER NOT NULL DEFAULT 2 CHECK(storage_version=2),
            UNIQUE(legacy_account_id,crime),
            CHECK(legacy_account_id IS NULL OR legacy_account_id=account_id)
        )""")
        db.execute("""INSERT INTO saved_cases_all
            (id,account_id,crime,pages,created_at,updated_at,legacy_account_id,deleted_at)
            SELECT id,account_id,crime,pages,created_at,updated_at,legacy_account_id,deleted_at FROM saved_cases""")
        db.execute('DROP TABLE saved_cases')
        db.execute('ALTER TABLE saved_cases_all RENAME TO saved_cases')
        db.execute('CREATE INDEX saved_cases_account ON saved_cases(account_id,id)')
    result=db.execute("""INSERT INTO saved_cases(account_id,crime,pages,legacy_account_id)
        SELECT account_id,crime,pages,account_id FROM case_answers
        WHERE crime IN ('fraud','theft','assault','injury','intimidation','defamation')
        ON CONFLICT(legacy_account_id,crime) DO NOTHING""")
    return result.rowcount
