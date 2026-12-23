"""Copy a SQLite snapshot to a NEW file; never overwrite a live database."""
import argparse
import os
from contextlib import closing
from pathlib import Path
import sqlite3


def snapshot(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    # Exclusive creation also protects a source alias or existing backup.
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as reader:
        with closing(sqlite3.connect(destination)) as writer:
            reader.backup(writer)
            if writer.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Backup integrity check failed; do not use this copy.")
            if writer.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("Backup foreign-key check failed; do not use this copy.")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination", help="New file in an existing private directory")
    args = parser.parse_args()
    try:
        snapshot(args.source, args.destination)
    except (OSError, sqlite3.Error, ValueError):
        parser.exit(1, "Backup failed. Source unchanged; inspect the destination before retrying.\n")
    print("Snapshot copied and checked. Keep it private; no retention or encryption was applied.")
