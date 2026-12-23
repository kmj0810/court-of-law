"""Manually checked official references. Runtime never fetches these URLs."""
from copy import deepcopy

CHECKED_ON = "2026-11-19"
LAW_URL = "https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1022927943"
SOURCES = {
    "criminal_347": {
        "title": "형법 제347조(사기)", "url": LAW_URL,
        "version_effective_on": "2026-10-02", "law_number": "법률 제22007호",
        "scope": "거짓 설명과 재물 교부·재산상 이익 취득의 관계를 검토하는 일반 근거",
        "note": "법정형 안내·사건의 성립 여부 판단에 사용하지 않습니다.",
    },
    "criminal_352": {
        "title": "형법 제352조(미수범)", "url": LAW_URL,
        "version_effective_on": "2026-10-02", "law_number": "법률 제22007호",
        "scope": "사기 미수의 처벌 규정이 존재하므로 미전달만으로 검토를 종료하지 않음",
        "note": "실행 착수 등 요건은 이 설문으로 확인하지 않으며 미수 성립을 판단하지 않습니다.",
    },
    "criminal_1": {
        "title": "형법 제1조(범죄의 성립과 처벌)",
        "url": "https://www.law.go.kr/LSW/lsInfoR.do?ancYnChk=0&chrClsCd=010202&efYd=20261002&lsiSeq=290185&urlMode=lsInfoP",
        "version_effective_on": "2026-10-02", "law_number": "법률 제22007호",
        "scope": "행위 당시 법률 및 법률 변경에 따른 적용 관계의 확인",
        "note": "현재 법령 버전의 시행일과 사건 적용 여부는 별개입니다.",
    },
    "supreme_2012do14516": {
        "title": "대법원 2016. 4. 28. 선고 2012도14516 판결",
        "url": "https://www.law.go.kr/LSW/precInfoP.do?precSeq=194869",
        "decided_on": "2016-04-28", "court": "대법원", "case_number": "2012도14516",
        "scope": "사기 일반의 설명·거래 결정 사이 연결 및 차용 당시 의사·능력의 검토",
        "note": "차용사기의 단순 미상환 구별 기준은 대여금에만 연결하며 유사 사건 판정에 사용하지 않습니다.",
    },
}


def references(ids):
    return [dict(id=key, checked_on=CHECKED_ON, **deepcopy(SOURCES[key]))
            for key in SOURCES if key in ids]
