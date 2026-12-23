# 공개 배포 전 실행·복구 점검

권장 구성: 단일 서버 + 영구 로컬 디스크의 SQLite + Waitress + HTTPS 역방향 프록시. 여러 서버 인스턴스나 임시 디스크에는 현재 DB를 두지 않는다. 현재 Python 3.12.10 / Flask 3.1.3 / Waitress 3.0.2에서 검사했다.

## 실행 설정
- 가상환경에서 requirements.txt를 설치한다. 실행은 `python serve_production.py`이다. Flask 개발 서버를 공개하지 않는다.
- LAWCOURT_ENV=production
- LAWCOURT_SECRET_KEY: 호스팅 비밀 설정에서 생성한 최소 32자 이상의 무작위 값. 저장소·문서·로그에 실제 값을 넣지 않는다. 재시작마다 바꾸지 않는다.
- LAWCOURT_ACCOUNT_DB: 영구 디스크의 기존 accounts.sqlite3 절대 경로. 기존 DB 파일이 없으면 운영 실행을 거부한다. 최초 신규 설치는 별도로 초기화·마이그레이션한 DB를 준비한다.
- LAWCOURT_BASE_URL: 실제 HTTPS 도메인. 경로·인증값·질의 문자열 없이 설정한다.
- LAWCOURT_ALLOWED_HOSTS: 허용한 실제 도메인 목록(쉼표 구분). 기준 주소의 호스트와 일치해야 한다.
- PORT: 내부 포트(기본 8000). 앱은 127.0.0.1에서만 수신한다. 인터넷 공개 포트를 직접 열지 않는다.
- 메일: LAWCOURT_GMAIL_ADDRESS / LAWCOURT_GMAIL_APP_PASSWORD. 로컬 DPAPI 파일을 서버로 복사하지 말고 호스팅 비밀 설정을 사용한다.
- Google 로그인 사용 시 LAWCOURT_GOOGLE_CLIENT_ID / LAWCOURT_GOOGLE_CLIENT_SECRET 및 실제 HTTPS 콜백 주소를 Google 콘솔에 등록한다.
- 법제처 인증값은 이번 정적 판례 표시 실행에 필요하지 않다.

## HTTPS 프록시
프록시는 같은 서버의 127.0.0.1:8000으로 전달하고 원래 Host를 보존한다. 클라이언트가 보낸 Forwarded/X-Forwarded-* 값은 제거한 뒤 실제 연결의 X-Forwarded-Proto와 X-Forwarded-For만 재설정한다. Waitress는 루프백 프록시 한 개만 신뢰한다. 다른 네트워크 구성을 선택하면 신뢰 경계를 다시 검증해야 한다. 내부 포트는 방화벽으로 외부 접근을 차단한다. HTTPS가 아니거나 허용하지 않은 호스트이면 운영 모드는 거부한다.

## 정적 파일·로그
현재 작은 사이트는 Waitress/Flask의 정적 파일 경로를 그대로 사용할 수 있다. 프록시가 정적 파일을 담당할 경우 /static만 연결하고 instance·DB·백업·비밀 파일은 제공하지 않는다. HTML 오류에 디버그 추적을 공개하지 않는다. 접근 로그에 질의 문자열·폼 본문·쿠키·인증 헤더를 기록하지 않는다. 요청 경로·상태·응답 시간만 남기도록 프록시에서 설정한다. 로그 보관 기간도 공개 전 확정한다.

## DB 적용·복구
1. 서버 정상 종료 후 SQLite backup 기능으로 DB를 복사하고 코드 ZIP을 백업한다.
2. 백업 사본을 별도 경로로 복원해 integrity_check, foreign_key_check와 논리 내용 일치를 검사한다.
3. 별도 테스트 DB에서 `python migrate_saved_cases.py --db <테스트DB> --backup <새백업경로> --all-crimes`를 실행하고 반복 실행 시 추가 0건인지 검사한다. 운영 적용은 승인된 대상에만 같은 방식으로 실행한다.
4. 이전 전후 사건 ID·소유자·답변 JSON 원문·삭제 이력·다른 테이블의 동일성을 확인한다.
5. 검증 통과 후 승인된 대상 DB에 적용한다. 실패하면 롤백하고 백업과 일치하는지 검사한다. 필요할 경우 서버를 정지한 채 백업을 대상 DB로 복원하고 이전 코드 ZIP으로 돌아간다. WAL/SHM이 남아 있으면 활성 연결이 없는지 확인한 뒤 전문 절차로 처리한다.
6. 복구된 백업에는 삭제 전 내용이 있을 수 있다. 서비스 재개 전 삭제 이력을 재적용해 삭제 사건이 다시 열리지 않게 해야 한다.

## 삭제 범위·보존 정책(확정 필요)
사건 삭제는 현재 DB의 saved_cases 답변 원문을 비우고 연결된 기존 case_answers 원문도 확인 후 제거한다. 사건 ID·소유자·죄명·이전 식별자·삭제 시각만 최소 이력으로 남겨 재생성과 번호 재사용을 막는다. 관련 결과는 저장 답변에서 계산하므로 삭제 후 접근할 수 없다. 별도의 실제 사용자 삭제는 이번 검증에서 하지 않았다.
SQLite secure_delete는 해당 연결의 삭제 영역 처리를 돕지만 디스크 전체·SSD·외부 백업의 완전 삭제를 보장하지 않는다. 백업에는 삭제 전 원문이 남을 수 있다. 백업을 웹에서 격리하고 암호화·접근 제한하며 보존 기간(예: 짧은 순환 보관)을 운영자가 확정해야 한다. 이번 백업은 복구 근거이므로 자동 삭제하거나 외부로 전송하지 않았다. 공개 전 개인정보 처리방침에 수집 항목·목적·기간·삭제·백업 예외를 확정해야 한다.

## 배포 후 승인 체크리스트
- 실제 도메인의 TLS·허용 Host·Secure/HttpOnly/SameSite 쿠키·재시작 후 세션 검증
- 이메일 인증/재설정과 Google 로그인 실제 수신·콜백 검사
- 별도 검증 계정으로 6개 죄명 신규 2건씩 작성, 결과 직행, 수정 격리, 삭제/취소 및 다른 계정 접근 거부
- 재시작·재이전·백업 복구 뒤 삭제 사건 재생성 및 번호 재사용 방지
- PC·태블릿·휴대전화 실제 기기에서 설문/재판/결과지 확인
- 공식 판례 링크·시행일·후속 판결 미확인 표시 재검토
- 저장소 및 배포 산출물에 DB·백업·비밀값이 없는지 검사
- 취약점 도구 검사와 외부 보안 검토, 동시 접속 부하 및 디스크 용량·오류 로그 확인

필요한 계정/승인: 호스팅 계정, 도메인·DNS 권한, 발송 메일 계정, Google 로그인을 유지할 경우 해당 콘솔 권한. 서버·영구 디스크·백업·도메인·메일 사용량에서 비용이 발생할 수 있다. 업체/요금제는 아직 선정하지 않아 금액은 확정하지 않는다. 실제 공개 배포·결제·운영 DB 외부 이전은 수행하지 않았다.

공식 실행 참고: https://flask.palletsprojects.com/en/stable/deploying/ / https://docs.pylonsproject.org/projects/waitress/en/stable/ / https://docs.pylonsproject.org/projects/waitress/en/latest/reverse-proxy.html

## 운영 준비 파일 (2026-11-24)
- 상세 실행·백업·복구: [deploy/OPERATIONS.md](deploy/OPERATIONS.md)
- 미정 개인정보 정책: [deploy/PRIVACY-DECISIONS.md](deploy/PRIVACY-DECISIONS.md)
- 무료/저비용 비교: [deploy/HOSTING.md](deploy/HOSTING.md)
- 운영 설정 예시: deploy/production.env.example, deploy/Caddyfile.example, deploy/lawcourt.service.example
- 읽기 전용 사전 검사: python deployment_check.py
- 신규 파일 전용 백업·복원 사본 검사: python backup_database.py <원본> <새 대상>
- 설치된 의존성 고정 목록: deploy/requirements-lock.txt (다른 OS의 설치 검증은 별도)

예시는 실제 서버에 적용하지 않았다. Windows 격리 Waitress 시험은 통과했지만 Linux systemd/Caddy 설정·실제 TLS·외부 이메일/Google 인증은 미검증이다.
