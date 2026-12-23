"""Reviewed judgments and bounded comparisons, never sentencing predictions."""
import json
from pathlib import Path
from case_answers import CaseAnswers, load_case_answers
from injury_questionnaire import is_new, states_for
from injury_trial import build_injury_trial

LAW = dict(title='형법 제257조 — 상해·존속상해',
           text='제1항 일반 상해의 법정형은 7년 이하의 징역, 10년 이하의 자격정지 또는 1천만 원 이하의 벌금입니다. 사용자 사건의 예상 처벌이 아닙니다.',
           reason='부상이 법률상 상해에 해당하는지와 해당 행동 때문에 생겼는지를 구분해 살피기 위한 규정입니다.',
           url='https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1031011347',
           effective='2026-10-02', checked='2026-11-24')


def load_precedents():
    return json.loads(Path(__file__).with_name('injury_precedents.json').read_text(encoding='utf-8'))


def build_injury_result(pages):
    if is_new(pages.get('1', {})):
        case = load_case_answers('injury', pages)
    else:
        case = CaseAnswers('injury', {}, {}, states_for({}), [])
        for state in case.states.values():
            state.update(state='uncollected', display='과거 설문에서 새 의미로 수집하지 않음')
    trial = build_injury_trial(pages)
    items = load_precedents()
    for item in items:
        acts = set(case.value('i_q2') or [])
        status = '비교 불가'
        if acts and not acts & {'5','6','7'}:
            status = '공통점' if acts & set(item['actions']) else '차이점'
        item['rows'] = [
            dict(label='행동 종류(정도·순서·고의는 별도)',status=status,mine=case.states['i_q2']['display'],theirs=item['action_note']),
            dict(label='부상의 존재·정도와 행동의 인과관계',status='비교 불가',mine=case.states['i_q1']['display']+' / '+case.states['i_q8']['display'],theirs='아래 판결의 심리·판단 내용 참조. 사용자의 부상명·시점 선택만으로 같은 입증 상태가 아님'),
            dict(label='진료 자료의 실제 내용·신빙성',status='비교 불가',mine=case.states['i_record_content']['display'],theirs='법원이 실제 기록으로 판단한 내용이며 현재 자료의 진위나 진단을 검증한 것이 아님'),
            dict(label='치료·일상생활 영향',status='비교 불가',mine=case.states['i_q4']['display']+' / '+case.states['i_q5']['display'],theirs=item['treatment']),
            dict(label='합의·전과 등 양형 사정',status='비교 불가',mine='현재 설문만으로 같은 조건인지 확인하지 않음',theirs=item['sentencing']),
        ]
        item['relevance'] = trial['precedents'].get(item['id'], '현재 답변에서 대본 연결 조건이 충족되지 않음 — 실제 판결 소개로만 표시')
        item['mentioned'] = item['id'] in trial['cited']
    material_message = case.states['i_q7']['display'] if case.schema_version == 2 else '이전 설문의 자료 응답과 원문은 사건 요약서에서 확인할 수 있습니다.'
    return dict(cases=items,law=LAW,trial=trial,material_message=material_message,
                preparation=['행동 전후가 포함된 영상·사진·진술이 있다면 원문과 작성·촬영 시점을 구분한 자료',
                             '진료 자료가 있다면 검사·관찰 소견, 본인이 호소한 증상, 의사의 원인 판단을 구분한 기록',
                             '증상을 처음 알게 된 때와 실제 진료·치료 경과, 기존 부상이나 다른 원인 가능성을 확인할 자료'],
                questions=['부상 상태와 일상생활 영향을 볼 때 어떤 점을 더 확인해야 하나요?',
                           '이 행동과 부상의 관련성을 살피려면 각 자료를 어떻게 대조해야 하나요?',
                           '당시 상황에 따라 상해·폭행 또는 다른 규정을 구분할 때 무엇을 확인해야 하나요?'],
                checks=[s['label'] for s in case.states.values() if s['state'] in ('unknown','unconfirmed','unanswered')])
