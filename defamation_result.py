"""Official outcomes and bounded item comparisons; never sentencing predictions."""
import json
from pathlib import Path
from case_answers import CaseAnswers, load_case_answers
from defamation_questionnaire import is_new, states_for
from defamation_trial import build_defamation_trial, response_conflicts

LAW = dict(title='형법 제307조·제310조·제312조 / 정보통신망법 제70조',
 text='형법 제307조는 사실 또는 허위사실 적시를 구분합니다. 제310조는 제307조 제1항의 진실한 사실과 공익 관련 요건을 정합니다. 제312조는 고소 및 피해자 의사를 죄명별로 구분합니다. 온라인 표현은 정보통신망법 제70조의 비방 목적 등 요건을 별도로 확인합니다.',
 reason='표현의 사실성, 대상 특정, 공개 범위와 공익 관련 사정이 쟁점이 될 수 있기 때문입니다. 온라인 여부나 진실하다는 응답만으로 적용 법률이나 범죄 성립이 확정되지 않습니다.',
 url='https://www.law.go.kr/LSW/lsLinkProc.do?chrClsCd=010202&joNo=030700000%5E031000000%5E031200000&lsId=001692&mode=2',
 effective='2026-10-02',checked='2026-11-24',
 network_url='https://www.law.go.kr/LSW/lsInfoP.do?lsId=000030',
 history_note='2022도4171은 당시 정보통신망법 제70조 제1항에 관한 판결입니다. 현재 제70조 제2항의 벌금 상한은 2026년 개정으로 7천만 원이며 과거 판례의 5천만 원과 다릅니다. 판례 당시 조문을 현재 사건에 그대로 적용하지 않습니다. 행위일별 법령·경과 규정은 별도 확인이 필요합니다.')


def load_precedents():
    return json.loads(Path(__file__).with_name('defamation_precedents.json').read_text(encoding='utf-8'))


def build_defamation_result(pages):
    if is_new(pages.get('1',{})):
        case = load_case_answers('defamation',pages)
    else:
        case = CaseAnswers('defamation',{},{},states_for({}),[])
        for state in case.states.values():
            state.update(state='uncollected',display='과거 설문에서 새 의미로 수집하지 않음')
    trial = build_defamation_trial(pages); items = load_precedents()
    for item in items:
        methods = set(case.value('d_q2') or [])
        status = '비교 불가'
        if item['methods'] and methods and not methods & {'6','7'} and not response_conflicts(case):
            status = '공통점' if methods & set(item['methods']) else '차이점'
        item['rows'] = [
            dict(label='전달 방식 일부',status=status,mine=case.states['d_q2']['display'],theirs=item['method_note']),
            dict(label='실제 표현·진실 여부',status='비교 불가',mine=case.states['d_q1']['display']+' / '+case.states['d_q6']['display'],theirs='유형과 사용자 입장은 실제 표현과 법원의 사실 인정과 다름'),
            dict(label='공개 범위·전파가능성',status='비교 불가',mine=case.states['d_q4']['display'],theirs='관계·장소·실제 발언의 구체적 사정을 함께 심리한 판례와 동일성 미확인'),
            dict(label='표현 목적·공익 관련 사정',status='비교 불가',mine=case.states['d_q8']['display'],theirs='사용자가 전한 설명과 법원이 인정한 주요 동기는 구분 필요'),
            dict(label='자료·절차·형량',status='비교 불가',mine=case.states['d_q7']['display'],theirs=item['sentencing']),
        ]
        item['relevance'] = trial['precedents'].get(item['id'],'현재 답변에서 핵심 대본 연결 조건이 충족되지 않음 — 실제 판결 소개로만 표시')
        item['mentioned'] = item['id'] in trial['cited']
    material_message = case.states['d_q7']['display'] if case.schema_version==2 else '이전 설문의 자료 응답과 원문은 사건 요약서에서 확인할 수 있습니다.'
    return dict(cases=items,law=LAW,trial=trial,material_message=material_message,
                preparation=['실제 표현 한 건의 원문과 앞뒤 맥락·게시 시점·공개 설정을 구분한 자료',
                             '표현 대상을 알아볼 수 있었던 사정과 전달받은 사람의 관계를 확인할 자료',
                             '사실 여부를 판단한 원자료, 표현 목적의 설명과 그 출처, 처벌 의사 표시가 있다면 그 기록'],
                questions=['표현 중 사실 주장과 의견·평가는 어떻게 구분하나요?',
                           '전달 범위와 관계를 볼 때 어떤 자료를 더 확인해야 하나요?',
                           '진실 여부·공익 관련 사정·온라인 게시에 따라 검토 규정이 어떻게 달라지나요?'],
                checks=[s['label'] for s in case.states.values() if s['state'] in ('unknown','unconfirmed','unanswered')])
