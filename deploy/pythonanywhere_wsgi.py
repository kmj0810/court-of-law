"""Load the existing Flask application with private PythonAnywhere settings."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ('LAWCOURT_SECRET_KEY', 'LAWCOURT_ACCOUNT_DB', 'LAWCOURT_BASE_URL', 'LAWCOURT_ALLOWED_HOSTS')
OPTIONAL = ('LAWCOURT_GMAIL_ADDRESS', 'LAWCOURT_GMAIL_APP_PASSWORD',
            'LAWCOURT_GOOGLE_CLIENT_ID', 'LAWCOURT_GOOGLE_CLIENT_SECRET')


def load_application(config_file):
    config_file = Path(config_file).resolve(strict=True)
    if config_file.is_relative_to(ROOT):
        raise ValueError('Keep private settings outside the project.')
    settings = json.loads(config_file.read_text(encoding='utf-8'))
    if not isinstance(settings, dict) or set(settings) - set(REQUIRED + OPTIONAL):
        raise ValueError('Unexpected deployment setting.')
    if any(not isinstance(settings.get(key), str) or not settings[key].strip() for key in REQUIRED):
        raise ValueError('Required deployment settings are missing.')
    if any(not isinstance(settings.get(key, ''), str) for key in OPTIONAL):
        raise ValueError('Invalid optional deployment setting.')
    for first, second in (OPTIONAL[:2], OPTIONAL[2:]):
        if bool(settings.get(first)) != bool(settings.get(second)):
            raise ValueError('Both credentials in a pair are required.')
    database = Path(settings['LAWCOURT_ACCOUNT_DB'])
    if not database.is_absolute() or database.resolve().is_relative_to(ROOT):
        raise ValueError('Use an absolute private database path outside the project.')
    os.environ['LAWCOURT_ENV'] = 'production'
    for key in REQUIRED + OPTIONAL:
        os.environ[key] = settings.get(key, '')
    sys.path.insert(0, str(ROOT))
    # Validate before app.py can run its normal database initialization.
    from deployment_check import check
    check()
    from app import app
    return app
