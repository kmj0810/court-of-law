# PythonAnywhere 무료 배포 준비 — 2026-11-26

상태: 로컬 준비 전용. 계정 생성·외부 업로드·공개는 별도 승인 후 진행한다. UI·설문·판례·저장 로직은 그대로 사용한다. 기존 PC의 instance/accounts.sqlite3와 인증정보를 업로드하지 않는다.

## 실행과 버전

현재 검증 기준은 Python 3.12.10, Flask 3.1.3, Authlib 1.9.8, requests 2.34.2, Waitress 3.0.2다. requirements.txt를 그대로 설치한다. PythonAnywhere 계정의 시스템 이미지에서 Python 3.12를 선택하고 가상환경과 Web 탭 Python 버전을 일치시킨다. Windows .venv는 업로드하지 않고 Linux에서 새로 만든다. 설치된 Python 3.12 패치 버전과 pip check 결과를 기록한다.

PythonAnywhere는 관리형 WSGI다. serve_production.py, run-local.ps1, Flask app.run, Waitress, Caddy를 실행하지 않는다. WSGI 설정은 기존 app.py의 app을 application으로 제공한다. Waitress 패키지는 기존 requirements의 호환성을 위해 유지하되 여기서는 실행하지 않는다. 추가 라이브러리는 없다.

## 경로와 체험용 DB

- 코드: /home/YOUR_USERNAME/lawcourt
- 새 체험 DB: /home/YOUR_USERNAME/lawcourt-data/demo.sqlite3
- 비밀 설정: /home/YOUR_USERNAME/.config/lawcourt/pythonanywhere.config.json
- 백업: /home/YOUR_USERNAME/lawcourt-backups (웹 경로 밖)

PC DB를 복제하지 않는다. init_demo_db.py는 빈 파일을 배타적으로 생성한 뒤 기존 스키마 생성 함수를 재사용한다. 계정·사건·세션은 0건이다. --db는 절대 경로가 필수이고 프로젝트 내부, 기존 파일·별칭은 거부한다. 기존 파일이 있으면 초기화·재이전·덮어쓰지 않는다. 이 절차는 첫 설치에서 한 번만 실행한다. 재시작 때는 같은 파일을 그대로 사용한다.

승인 후 서버에서 실행할 절차 예시(지금 실행하지 않음):

```sh
mkdir -p ~/lawcourt-data ~/lawcourt-backups ~/.config/lawcourt
chmod 700 ~/lawcourt-data ~/lawcourt-backups ~/.config/lawcourt
mkvirtualenv --python=/usr/bin/python3.12 lawcourt
cd ~/lawcourt
pip install --no-cache-dir -r requirements.txt
pip check
python deploy/init_demo_db.py --db /home/YOUR_USERNAME/lawcourt-data/demo.sqlite3
chmod 600 ~/lawcourt-data/demo.sqlite3
```

생성 실패 시 중단한다. 실패한 새 파일은 자동 삭제하지 않는다. 기존 DB로 경로를 바꾸거나 무작정 재시도하지 말고 원인을 확인한다. 빈 DB에 예제 계정이나 실제 사용자를 미리 넣지 않는다. 사용자가 공개 체험에서 직접 가입한 데이터는 이후 영구 파일에 저장된다.

## 비밀 설정과 WSGI 연결

deploy/pythonanywhere.config.example.json을 비공개 경로의 pythonanywhere.config.json으로 복사해 수정한다. 실제 비밀키를 저장소·채팅·로그에 넣지 않는다. 프로젝트 밖 설정 파일에 chmod 600을 적용한다. LAWCOURT_SECRET_KEY는 서버에서 secrets.token_urlsafe(48) 등으로 생성해 비공개 파일에 저장하며 매 재시작 때 바꾸지 않는다.

- LAWCOURT_BASE_URL: https://YOUR_USERNAME.pythonanywhere.com (EU 계정이면 실제 제공 주소 사용)
- LAWCOURT_ALLOWED_HOSTS: 위 주소의 호스트, 경로·https:// 제외
- LAWCOURT_ACCOUNT_DB: 위 새 체험 DB의 절대 경로
- Google과 Gmail 항목: 기존 방식을 그대로 사용한다. 빈 쌍은 미설정이며 인증 기능이 검증됐다는 뜻이 아니다. 하나만 입력한 불완전한 쌍은 실행을 거부한다.

Web 탭의 Manual configuration에서 Python 3.12와 새 가상환경을 선택한다. 승인된 WSGI 파일에 deploy/pythonanywhere_wsgi.example.py 내용을 복사하고 YOUR_USERNAME만 실제 이름으로 바꾼다. 설정은 Flask import 전에 로드된다. production 모드를 강제하고 기존 HTTPS·호스트·DB 스키마·무결성 검사를 통과해야 실행한다. DB가 없거나 잘못된 경우 자동 생성하지 않는다. 기존 PC 로컬 실행에는 이 연결을 적용하지 않는다.

PythonAnywhere의 WSGI가 제공한 wsgi.url_scheme을 그대로 사용한다. 임의로 ProxyFix를 추가하거나 클라이언트의 X-Forwarded-Proto를 신뢰하지 않는다. 공개 전에 실제 HTTPS에서 요청이 정상이며 HTTP 요청이 차단되거나 플랫폼에서 HTTPS로 전환되는지 확인한다. HTTPS 요청까지 400이 나면 로그에서 원인을 확인하고 플랫폼의 프록시 계약을 확인하기 전 보안 검사를 끄지 않는다. Web 탭의 Force HTTPS를 켜고 TLS를 확인한다. 기본 pythonanywhere.com 주소의 인증서는 플랫폼이 제공한다.

## 정적 파일과 업로드 범위

코드의 url_for('static', filename=...)와 기존 /static 경로를 유지한다. Web > Static files는 /static/ → /home/YOUR_USERNAME/lawcourt/static/ 한 개만 연결한다. 프로젝트 전체, /instance, DB·백업·.config 디렉터리는 절대로 매핑하지 않는다. DB·비밀 설정의 URL 접근이 404인지 실제 확인한다.

로컬에서 python deploy/build_pythonanywhere.py --output <프로젝트 밖 새 ZIP 절대경로>로 생성한다. 허용한 root Python 코드·판례 JSON·requirements·templates·static·PythonAnywhere 준비 문서만 포함한다. 계정 DB·instance·.venv·.env·Git·테스트·로그·백업·로컬 인증 파일은 제외한다. 기존 ZIP을 덮어쓰지 않는다. DEPLOY-MANIFEST.json에 파일별 크기·해시가 포함된다. ZIP을 로컬에서 만드는 것은 업로드 승인이 아니다. 실제 업로드 전에 목록과 비밀정보 검사를 다시 확인한다.

GitHub는 필요하지 않다. 승인 후 PythonAnywhere Files에서 선별 ZIP을 올릴 수 있다. 비밀 설정과 DB는 서버에서 새로 만들고, 기존 PC 파일은 올리지 않는다. .gitignore는 보조 장치일 뿐 수동 ZIP·이미 추적된 파일을 보호하지 않으므로 이 패키징 목록을 사용한다.

## Google 로그인·이메일

Google Cloud OAuth 웹 클라이언트에 실제 주소의 https://YOUR_USERNAME.pythonanywhere.com/auth/google/callback을 승인된 redirect URI로 등록한다. 현재 코드의 openid email/PKCE 방식을 유지한다. 기존 localhost URI는 삭제하지 않고 배포 URI를 추가한다. 클라이언트 비밀은 비공개 JSON에만 넣는다. 동의 화면의 테스트/게시 상태와 접근 가능한 사용자 범위를 콘솔에서 확인한다. 플랫폼 배포 승인은 Google 설정 변경·외부 동의 화면 게시 승인과 구분한다.

무료 외부 통신은 HTTP(S) 허용 목록과 프록시에 제한된다. Google 관련 도메인이 목록에 있지만 토큰 교환·서명키 조회와 실제 로그인 완료를 해당 계정에서 확인해야 한다. requests/Authlib가 플랫폼 프록시를 사용하는지 검사한다. 외부 통신 제한을 우회하거나 유료 플랜으로 자동 변경하지 않는다.

메일은 기존 smtp.gmail.com:465 SSL 및 Gmail 앱 비밀번호를 유지한다. 과거 플랫폼 운영자 안내에는 무료 계정의 Gmail SMTP 예외가 있었지만, 현재 전용 도움말은 조회 시 404여서 최신 허용을 확정하지 못했다. 서버 계정에서 465번 TLS 연결 가능 여부와 본인 테스트 수신 주소의 인증·재설정 메일 수신을 확인하기 전 발송 가능으로 보고하지 않는다. Google 계정의 앱 비밀번호 자격도 별도 확인한다. 실패하면 중단하고 지원 문의 또는 별도 승인된 대안을 검토한다. 기존 발송 구현을 임의로 교체하지 않는다.

## 무료 한도·용량·SQLite

무료: 512MiB 파일 공간, 웹앱 1개·worker 1개, 웹앱 유효기간 1개월(대시보드에서 만료 전에 연장), 콘솔 2개. 신규 무료 계정에는 MySQL·예약 작업이 없다. 100 CPU초/일은 콘솔 등 작업 한도이며 공식 안내상 웹앱 CPU 제한과 다르다. 저속/저대역폭·서비스 가용성 제한이 있으므로 동시 사용자 성능을 보장하지 않는다.

ZIP, 압축 해제 코드, 가상환경, pip 캐시, DB, 백업, 로그가 모두 용량을 쓴다. Windows 가상환경 측정은 Linux 설치 크기를 확정하지 못한다. --no-cache-dir 설치 후 서버 Files의 실제 사용량과 du -sh ~/lawcourt ~/.virtualenvs/lawcourt ~/lawcourt-data ~/lawcourt-backups를 확인한다. 예제·중복 ZIP 정리는 사용자 승인 후 하며 기존 파일은 임의 삭제하지 않는다. 용량이 부족하면 무료 배포 가능 판정을 보류한다.

SQLite는 무료 파일 공간에 남지만 PythonAnywhere는 네트워크 파일시스템의 성능·잠금 문제로 운영 웹앱의 SQLite 사용을 권장하지 않는다. 현재 5초 lock timeout·짧은 연결·트랜잭션을 유지한다. WAL로 임의 전환하지 않는다. 단일 worker에서 요청이 직렬 처리돼도 콘솔·백업·다른 프로세스와의 잠금은 가능하다. 로컬 동시 쓰기·잠금 시험은 서버 파일시스템을 검증한 것이 아니다. 소규모 체험 후 동시 접속·로그인·서로 다른 사건 저장과 무결성 검사를 실제 계정에서 수행한다. 실제 민감한 사건의 장기 보관 서비스로 무조건 안전하다고 안내하지 않는다.

## 재시작·백업·복구·개인정보

별도 가상 계정에서 가입→6개 죄명 각각 사건 2개 저장→수정→결과지→logout/login을 확인한다. Web Reload 후 같은 계정으로 사건 ID·답변·삭제 이력을 비교한다. 삭제는 가상 사건만 대상으로 취소·실행·기존 URL 차단·재시작 후 재생성 방지를 검사한다. 다른 계정의 조회·수정·삭제를 차단하는지도 확인한다. 사용자 기존 사건은 테스트에 쓰지 않는다.

기존 backup_database.py <체험DB> <새 백업파일>을 사용한다. 파일을 직접 덮어쓰는 복사는 피한다. 별도 새 경로 복원·integrity_check·foreign_key_check·내용 일치를 검사하고 새 비공개 설정의 DB 경로로만 복구 시험한다. 실패 시 서비스 재개하지 않는다. 계정 탈퇴·사건 삭제 전 원문이 백업에 남을 수 있고 복원 시 삭제 이력을 재적용해야 한다. 무료 계정의 예약 작업이 없어 자동 정기 백업을 보장하지 않으며 수동·외부 비공개 보관 방식을 운영자가 결정해야 한다. 백업 보존 기간은 이번 작업에서 정하지 않는다.

개인정보 처리방침·해외 저장 고지/필요한 절차·체험 서비스의 입력 범위·계정 처리·로그 및 백업 보존 기간을 공개 전에 결정한다. 플랫폼 접근 로그가 경로/질의 문자열을 기록하는지, 인증 callback의 code/state나 재설정 token이 남는지 실제 로그로 확인해야 한다. 앱의 제한된 오류 로그만으로 플랫폼 로그까지 안전하다고 판단하지 않는다. 설정·쿠키·본문·사용자 답변을 진단 로그에 출력하지 않는다.

## 공개 승인 전 통과 기준

- Python 3.12 Linux에서 requirements 설치와 pip check 통과, 512MiB 내 실제 설치 여유 확인
- 빈 새 DB·비공개 파일 권한·static 매핑·HTTPS/Host/Secure 쿠키·디버그 비활성화 확인
- Google 로그인 완료와 본인 이메일 인증·비밀번호 재설정 수신 확인
- 6개 죄명 설문→요약→재판→결과지, 초상·이미지·원문 링크, PC/모바일 확인
- 재시작/동시 저장/타인 접근/삭제·취소/백업 복구 검증
- 개인정보·로그·백업 정책 결정 및 월별 연장 담당 지정

로컬 통과만으로 위 원격 항목을 완료 처리하지 않는다. Web 앱 생성/Reload는 외부에 응답 가능한 상태를 만들 수 있으므로 계정 생성·업로드와 함께 별도 공개 승인 범위를 먼저 확인한다.

## 공식 근거

- https://help.pythonanywhere.com/pages/Flask/
- https://help.pythonanywhere.com/pages/PythonVersions/
- https://help.pythonanywhere.com/pages/EnvironmentVariables/
- https://help.pythonanywhere.com/pages/StaticFiles/
- https://help.pythonanywhere.com/pages/HTTPSSetup/
- https://help.pythonanywhere.com/pages/FreeAccountsFeatures/
- https://help.pythonanywhere.com/pages/WhatAreCPUSeconds/
- https://blog.pythonanywhere.com/129/
- https://help.pythonanywhere.com/pages/MySiteIsSlow/
- https://www.pythonanywhere.com/whitelist/
- https://flask.palletsprojects.com/en/stable/deploying/proxy_fix/
