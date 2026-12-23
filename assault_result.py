"""Reviewed official assault judgments; comparisons never predict an outcome."""
import json
from pathlib import Path
from case_answers import CaseAnswers,load_case_answers
from assault_questionnaire import is_new,states_for
from assault_trial import build_assault_trial

LAW=dict(title='형법 제260조 — 폭행·존속폭행',
         text='제1항 일반 폭행의 법정형은 2년 이하의 징역, 500만 원 이하의 벌금, 구류 또는 과료입니다. 이는 사용자 사건의 예상 처벌이 아닙니다.',
         reason='사람의 신체에 대한 행동인지와 당시 경위를 살피기 위한 규정입니다. 제260조 제3항의 명시적 처벌불원 의사와 합의는 구분해야 합니다.',
         url='https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1026370073',effective='2026-10-02',checked='2026-11-24')


def load_precedents():
    return json.loads(Path(__file__).with_name('assault_precedents.json').read_text(encoding='utf-8'))


def build_assault_result(pages):
    if is_new(pages.get('1',{})):
        case=load_case_answers('assault',pages)
    else:
        case=CaseAnswers('assault',{},{},states_for({}),[])
        for state in case.states.values():state.update(state='uncollected',display='과거 설문에서 새 의미로 수집하지 않음')
    trial=build_assault_trial(pages);items=load_precedents()
    for item in items:
        acts=case.value('a_q1') or []
        act_status='비교 불가'
        if item['id'] != '231289' and acts and not set(acts)&{'5','6','7'}:
            act_status='공통점' if item['act'] in acts else '차이점'
        relation_status='비교 불가'
        if item['relation'] and case.states['a_q2']['state']=='answered':
            relation_status='공통점' if case.value('a_q2')==item['relation'] else '차이점'
        item['rows']=[
            dict(label='행동 종류(정도·순서·고의의 동일성은 제외)',status=act_status,mine=case.states['a_q1']['display'],theirs='공소사실에 기재된 행동이며 유무죄를 판단한 것은 아님' if item['id']=='231289' else '잡아당기는 행동이 인정된 폭행행위에 포함'),
            dict(label='가족 관계라는 점(구체적인 관계 동일성은 제외)',status=relation_status,mine=case.states['a_q2']['display'],theirs='시어머니와 며느리' if item['relation'] else '현재 설문 관계 구간에 정확히 대응하는 정보 확인 불가'),
            dict(label='부상과 행동의 인과관계·자료 내용',status='비교 불가',mine=case.states['a_q6']['display'],theirs='법원이 실제 기록으로 판단한 내용은 아래 근거 참조. 진료 응답만으로 같은 상해 또는 같은 입증 상태가 아님'),
            dict(label='처벌불원 의사의 내용·효력',status='비교 불가',mine=case.states['a_procedure']['display'],theirs='기소 전 명시적 의사표시의 효력이 인정됨' if item['id']=='231289' else '이 비교에 필요한 구체적인 의사표시 정보 확인 불가'),
            dict(label='합의·전과 등 양형 사정',status='비교 불가',mine='현재 설문만으로 판례와 같은 조건인지 확인하지 않음',theirs=item['sentencing']),
        ]
        item['relevance']=trial['precedents'].get(item['id'],'현재 답변에서 핵심 연결 조건이 충족되지 않음 — 실제 판결 소개로만 표시')
        item['mentioned']=item['id'] in trial['cited']
    preparation=['행동의 전후가 포함된 자료 원문과 확보 경위','부상 관련 진료 기록이 있다면 발생·진료 시점과 다른 원인 가능성을 구분한 기록','합의와 처벌 의사를 구분할 문서가 있다면 작성자·전달 대상·시점을 확인할 자료']
    questions=['이 행동과 당시 상황을 구분해 어떤 법률을 검토해야 하나요?','부상과 이번 행동의 관련성을 확인하려면 어떤 점이 더 필요한가요?','처벌불원 의사표시가 있다면 사건 유형·시점에 따라 어떤 효력이 있나요?']
    message=case.states['a_q7']['display'] if case.schema_version==2 else '이전 설문의 자료 응답과 원문은 사건 요약서에서 확인할 수 있습니다.'
    return dict(cases=items,law=LAW,trial=trial,material_message=message,preparation=preparation,questions=questions,
                checks=[s['label'] for s in case.states.values() if s['state'] in ('unknown','unanswered')])
