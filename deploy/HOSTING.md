# 배포 후보와 비용 — 2026-11-24 공식 가격 확인

| 후보 | 비용 예시 | 현재 프로젝트와의 관계 / 제한 |
|---|---|---|
| PythonAnywhere 무료 | 월 USD0 | 웹앱 1개·worker 1개·512MiB·1개월 만료, 외부 통신 제한. 가상 데이터 포트폴리오 검토용. Gmail SMTP/Google 외부 통신 가능 여부와 제한을 먼저 확인. 관리형 WSGI이므로 현재 Waitress/Caddy 템플릿과 호스트·프록시 경계가 다름. 이번에 배포 검증하지 않음 |
| PythonAnywhere Developer | 월 USD10 | 영구 파일 5GB, 관리형 WSGI·자체/기본 도메인과 SSL 지원. 서버 관리 부담은 작지만 저장·백업·보안 설정 별도 검증 필요. 무제한 처리량 보장 아님 |
| 단일 VPS (DigitalOcean 예시) | 2GiB/1vCPU USD12/월, 4GiB/2vCPU USD24/월 | 준비한 Waitress/Caddy/systemd 예시와 맞음. OS 패치·방화벽·TLS·백업·장애 대응을 직접 책임. 정적 파일을 포함한 프로젝트 전체 용량과 여유 디스크 확인 필요 |

추천: 현재 실행 구조를 그대로 검증하기 쉬운 단일 2GB 이상 VPS + 영구 SQLite. 용량·동시 부하 측정 전 성능 보장 없음. 포트폴리오 가상 사례 제한이라면 무료 관리형을 비교할 수 있으나 인증·저장 제한을 받아들이고 별도 검증해야 함. 무료를 이유로 임시 디스크에 실제 DB를 두지 않는다.
도메인·백업 저장소·메일·세금·환율·초과 사용료는 별도. 무료 SSL 인증서 사용 가능해도 도메인/서버는 무료라는 뜻이 아님. 업체와 지역은 미선정이며 계정·구매·공개는 실행하지 않음.

공식 출처:
https://www.pythonanywhere.com/pricing/
https://help.pythonanywhere.com/pages/FreeAccountsFeatures/
https://www.digitalocean.com/pricing/droplets
https://flask.palletsprojects.com/en/stable/deploying/waitress/
https://caddyserver.com/docs/caddyfile/directives/reverse_proxy

승인 필요: 공개 대상(가상 데이터 포트폴리오/일반 서비스), 업체·지역·예산, 도메인·DNS, 메일/Google 계정 설정, 개인정보/백업 정책, 운영 DB 외부 이전 여부. 가격은 계약 전 다시 확인.
