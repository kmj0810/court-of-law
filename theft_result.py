"""Static verified judgments and cautious comparisons against reported theft answers."""
import json
from pathlib import Path
from case_answers import CaseAnswers, load_case_answers
from theft_questionnaire import is_new, states_for
from theft_trial import build_theft_trial

LAW = dict(title='형법 제329조 — 절도',
           text='타인의 재물을 절취한 경우를 규정합니다. 확인한 조문의 법정형은 6년 이하의 징역 또는 1천만 원 이하의 벌금입니다.',
           reason='물건의 소유·관리와 허락 여부, 가져간 목적과 행동을 구분해 검토하기 위한 조문입니다.',
           url='https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1028448813',
           effective='2026-10-02', checked='2026-11-24')


def load_precedents():
    return json.loads(Path(__file__).with_name('theft_precedents.json').read_text(encoding='utf-8'))


def build_theft_result(pages):
    if is_new(pages.get('1', {})):
        case = load_case_answers('theft', pages)
    else:
        case = CaseAnswers('theft', {}, {}, states_for({}), [])
    trial = build_theft_trial(pages)
    if case.schema_version != 2:
        case.states = states_for({})
        for state in case.states.values():
            state.update(state='uncollected', display='과거 설문에서 새 의미로 수집하지 않음')
    items = load_precedents()
    for item in items:
        rows = []

        def compare(label, key, theirs, display):
            state = case.states[key]
            status = '비교 불가'
            comparable = state['state'] == 'answered' and theirs is not None
            if key == 't_q3' and case.value(key) not in ('1', '2'):
                comparable = False
            if comparable:
                status = '공통점' if case.value(key) == theirs else '차이점'
            rows.append(dict(label=label, status=status, mine=state['display'], theirs=display))

        ownership = case.value('t_q2')
        ownership_status = '비교 불가'
        if ownership in ('2', '4'):
            ownership_status = '공통점'
        elif ownership == '1':
            ownership_status = '차이점'
        rows.append(dict(label='타인 소유라는 점(단독·공동의 동일성은 비교 제외)', status=ownership_status,
                         mine=case.states['t_q2']['display'], theirs='타인의 물건으로 인정한 사건'))
        compare('허락 여부', 't_q3', item['permission'], '허락 없는 사용·반출' if item['permission'] else '이 비교 항목에 대응하는 구체적 허락 경위 확인 불가')
        compare('장소 유형', 't_q5', item['place'], '공장·창고·영업점' if item['place'] else '현재 설문 장소 구간과의 대응 확인 불가')
        amount = case.value('t_value')
        status = '비교 불가'
        if amount is not None and item['amount'] is not None:
            status = '공통점' if int(amount) == item['amount'] else '차이점'
        rows.append(dict(label='사건 당시 전체 가치', status=status, mine=case.states['t_value']['display'],
                         theirs=f"{item['amount']:,}원" if item['amount'] is not None else '확인 불가'))
        quantity = case.value('t_quantity')
        status = '비교 불가'
        if quantity is not None and item['count'] is not None:
            status = '공통점' if int(quantity) == item['count'] else '차이점'
        rows.append(dict(label='물건 수량', status=status, mine=case.states['t_quantity']['display'],
                         theirs=f"{item['count']}개(대)" if item['count'] is not None else '설문 단위로 정확히 대응하지 않아 비교 불가'))
        rows.append(dict(label='허락 자료·개별 사용·반환 경위', status='비교 불가',
                         mine='자료 종류와 일부 행동에 관한 사용자 응답만 수집',
                         theirs='판결문에 인정된 구체적 경위와 자료 내용은 아래 판단 근거 참조'))
        rows.append(dict(label='합의·전과·건강 상태 등 양형 사정', status='비교 불가',
                         mine='현재 절도 설문에서 해당 정보를 수집하지 않음', theirs=item['sentencing']))
        item['rows'] = rows
        item['relevance'] = trial['precedents'].get(item['id'], '현재 답변만으로 핵심 쟁점의 연결 조건이 충족되지 않음')
        item['mentioned'] = item['id'] in trial['cited']
    preparation = ['소유자와 당시 관리자를 구분할 자료', '허락한 사람·허락 범위를 확인할 자료 원문',
                   '가져간 뒤 사용·처분·반환·회수의 경위를 각각 확인할 기록']
    questions = ['소유·관리·허락 관계에서 추가로 확인할 부분은 무엇인가요?',
                 '밝힌 목적과 사용·반환·회수 경위는 법적으로 어떻게 함께 검토하나요?']
    checks = [s['label'] for s in case.states.values() if s['state'] in ('unknown', 'unanswered')]
    material_message = case.states['t_q7']['display']
    if case.schema_version != 2:
        material_message = '이전 설문의 자료 응답은 사건 요약서에서 원문으로 확인할 수 있습니다.'
    return dict(cases=items, law=LAW, trial=trial, material_message=material_message, preparation=preparation,
                questions=questions, checks=checks)
