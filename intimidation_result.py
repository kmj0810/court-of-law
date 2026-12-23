"""Official outcomes and bounded item comparisons; never sentencing predictions."""
import json
from pathlib import Path
from case_answers import CaseAnswers, load_case_answers
from intimidation_questionnaire import is_new, states_for
from intimidation_trial import build_intimidation_trial, response_conflicts

LAW = dict(title='형법 제283조 — 협박·존속협박',
           text='제1항 일반 협박의 법정형은 3년 이하의 징역, 500만 원 이하의 벌금, 구류 또는 과료입니다. 사용자 사건의 예상 처벌이 아닙니다.',
           reason='상대방에게 어떤 해를 알렸고 그 뜻이 어떻게 전해졌는지, 당시 관계와 맥락을 함께 살피기 위한 규정입니다.',
           url='https://www.law.go.kr/LSW/lsLinkCommonInfo.do?lsJoLnkSeq=1026370011',effective='2026-10-02',checked='2026-11-24',
           history_url='https://www.law.go.kr/LSW/lsLinkProc.do?efYd=20101229&joNo=028300&lnkJoNo=undefined&lsClsCd=L&lsId=prec20101229&lsNm=%ED%98%95%EB%B2%95&mode=11',
           history_note='확인한 2010년 10월 16일 시행 연혁 조문과 현재 제283조의 문언은 같습니다. 다만 각 사건의 행위 당시 전체 법령·경과 규정을 대조한 것은 아닙니다. 2019년 판례의 정보통신망법 등 다른 죄명에 관한 당시 규정을 현재 사건에 그대로 적용하지 않습니다.',
           fear_url='https://www.law.go.kr/LSW/precInfoP.do?evtNo=2007%EB%8F%84606')


def load_precedents():
    return json.loads(Path(__file__).with_name('intimidation_precedents.json').read_text(encoding='utf-8'))


def build_intimidation_result(pages):
    if is_new(pages.get('1',{})):
        case = load_case_answers('intimidation',pages)
    else:
        case = CaseAnswers('intimidation',{},{},states_for({}),[])
        for state in case.states.values():
            state.update(state='uncollected',display='과거 설문에서 새 의미로 수집하지 않음')
    trial = build_intimidation_trial(pages); items = load_precedents()
    for item in items:
        methods = set(case.value('h_q2') or [])
        status = '비교 불가'
        if item['methods'] and methods and not methods & {'7','8'} and not response_conflicts(case):
            status = '공통점' if methods & set(item['methods']) else '차이점'
        item['rows'] = [
            dict(label='전달 방식 일부(표현·고의의 동일성은 제외)',status=status,mine=case.states['h_q2']['display'],theirs=item['method_note']),
            dict(label='실제 표현·해악의 내용과 전후 맥락',status='비교 불가',mine=case.states['h_q1']['display']+' / '+case.states['h_q5']['display'],theirs='설문은 내용의 유형을 받은 것이며, 판결문에서 심리한 실제 발언과 동일한지 확인하지 않음'),
            dict(label='도달·의미 인식과 반응',status='비교 불가',mine=case.states['h_receipt']['display']+' / '+case.states['h_q8']['display'],theirs='사용자 진술을 사실로 확정하지 않음. 상대방 반응 하나만으로 성립 여부를 비교하지 않음'),
            dict(label='자료 내용·진위·신빙성',status='비교 불가',mine=case.states['h_material_content']['display'],theirs='사용자가 선택한 자료 기재와 법원이 실제 기록으로 판단한 내용을 구분해야 함'),
            dict(label='처벌불원 의사·시점·효력',status='비교 불가',mine=case.states['h_procedure']['display'],theirs=item['procedure']),
            dict(label='형량·양형 사정',status='비교 불가',mine='사용자 사건의 처벌을 계산하지 않음',theirs=item['sentencing']),
        ]
        item['relevance'] = trial['precedents'].get(item['id'],'현재 답변에서 핵심 대본 연결 조건이 충족되지 않음 — 실제 판결 소개로만 표시')
        item['mentioned'] = item['id'] in trial['cited']
    material_message = case.states['h_q7']['display'] if case.schema_version==2 else '이전 설문의 자료 응답과 원문은 사건 요약서에서 확인할 수 있습니다.'
    return dict(cases=items,law=LAW,trial=trial,material_message=material_message,
                preparation=['메시지·녹음·영상이 있다면 앞뒤 맥락이 포함된 원문과 작성·전송 시점을 구분한 자료',
                             '내용을 전달한 사람, 실제 도달 여부, 의미 인식 여부를 각각 확인할 수 있는 자료',
                             '처벌불원 표시가 있다면 표시한 사람·내용·제출 대상·시점을 확인할 자료'],
                questions=['이 표현과 당시 맥락을 함께 볼 때 어떤 점을 더 확인해야 하나요?',
                           '직접 발언과 중간 전달자의 설명, 자료 기재를 어떻게 구분해야 하나요?',
                           '일반 협박과 다른 유형의 구분 및 처벌불원 의사표시의 효력은 어떻게 확인하나요?'],
                checks=[s['label'] for s in case.states.values() if s['state'] in ('unknown','unconfirmed','unanswered')])
