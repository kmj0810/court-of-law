"""Deployment-only checks and common response protections; local flow remains usable."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
from flask import abort,request


def configure_security(app):
    production=os.environ.get('LAWCOURT_ENV')=='production'
    if production:
        key=os.environ.get('LAWCOURT_SECRET_KEY','')
        origin=urlsplit(app.config['ACCOUNT_LINK_ORIGIN'])
        hosts=[x.strip() for x in os.environ.get('LAWCOURT_ALLOWED_HOSTS','').split(',') if x.strip()]
        db=Path(app.config['ACCOUNT_DB'])
        if len(key)<32 or origin.scheme!='https' or not origin.hostname or origin.path not in ('','/') or origin.query or origin.fragment or origin.username:
            raise RuntimeError('운영 비밀키와 HTTPS 기준 주소 설정이 필요합니다.')
        if not hosts or origin.hostname not in hosts or not db.is_absolute() or not db.is_file():
            raise RuntimeError('운영 호스트 허용 목록과 기존 영구 DB 경로를 확인해야 합니다.')
        required = {
            'accounts': {'id','username','password_hash','email','courtroom_design'},
            'case_answers': {'account_id','crime','pages'},
            'saved_cases': {'id','account_id','crime','pages','legacy_account_id','deleted_at','storage_version'},
        }
        try:
            with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)) as connection:
                for table, columns in required.items():
                    present={row[1] for row in connection.execute('PRAGMA table_info('+table+')')}
                    if not columns <= present:
                        raise ValueError('incomplete schema')
                if connection.execute('PRAGMA quick_check(1)').fetchone()[0]!='ok':
                    raise ValueError('invalid database')
        except (sqlite3.Error,ValueError) as error:
            raise RuntimeError('운영 DB 구조와 무결성을 확인해야 합니다. 자동 초기화하지 않았습니다.') from error
        app.config.update(SESSION_COOKIE_SECURE=True,TRUSTED_HOSTS=hosts,DEBUG=False,PROPAGATE_EXCEPTIONS=False)
    @app.before_request
    def require_https():
        if production and not request.is_secure:
            abort(400,description='HTTPS 연결이 필요합니다.')
    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
        form_action = "'self'"
        # Chromium also checks the redirect after the local Google sign-in POST.
        if app.config.get('GOOGLE_SIGN_IN') and request.endpoint in ('auth.login', 'google_auth.start'):
            form_action += ' https://accounts.google.com'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action " + form_action
        if production:response.headers['Strict-Transport-Security']='max-age=31536000'
        return response
