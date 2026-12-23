"""Compare reported answers with three reviewed judgments; no prediction or API."""
import json
from pathlib import Path

from case_answers import load_case_answers
from questionnaire import fields_for

PRECEDENTS = json.loads(Path(__file__).with_name('loan_precedents.json').read_text(encoding='utf-8'))


def build_loan_comparison(pages):
    case = load_case_answers('fraud', pages)
    result = {'notice': '내 사건은 사용자가 입력한 진술입니다. 판례의 법원 인정 사실과 구별하며, 아래 결과는 내 사건의 예상 처벌이 아닙니다.', 'cases': []}
    if case.value('q1') != '1':
        result['message'] = '현재 판례 비교는 대여금 거래만 지원합니다. 다른 유형의 기록과 기존 기능은 그대로 이용할 수 있습니다.'
        return result
    if case.schema_version != 2 or case.value('case_role') != '1':
        result['message'] = '돈을 건넨 거래 당사자 경로에서 비교할 수 있습니다. 과거 답변의 작성자 입장은 추정하지 않습니다. 기존 답변은 보존되며 질문지에서 확인·수정할 수 있습니다.'
        return result
    if case.value('q3') not in ('1', '3'):
        result['message'] = '금전 전달 여부가 확인되지 않거나 전달하지 않았다고 답했습니다. 실제 대여금을 받은 사건과의 비교는 제공하지 않습니다.'
        return result
    fields = {f.key: f for page in range(1, 4) for f in fields_for('fraud', page, case.answers)}

    def display(key):
        state = case.states.get(key, {})
        if state.get('display'):
            return state['display']
        value = case.value(key)
        if value is None:
            return '미입력'
        field = fields.get(key)
        if field and field.options:
            labels = dict(field.choice_items)
            return ' · '.join(labels[v] for v in (value if isinstance(value, list) else [value]))
        return str(value)

    for precedent in PRECEDENTS:
        identifier = precedent['id']
        rows = []

        def add(label, user, court, status='비교 불가', reason=''):
            rows.append(dict(label=label, user=user, court=court, status=status, reason=reason))

        add('거래 유형', '대여금 거래라고 답함', '대여금 거래', '공통점', '거래 유형만 공통이며 사기 성립이 같다는 뜻은 아닙니다.')
        amount = precedent['damage_won']
        user_amount = case.value('amount')
        amount_note = precedent.get('damage_status', '판결문에서 인정한 금액')
        if user_amount is not None:
            status = '공통점' if int(user_amount) == amount else '차이점'
            user_text = f'{int(user_amount):,}원이라고 답함'
            reason = '입력 금액과 숫자를 비교합니다. 금액이 같아도 사건의 법적 의미는 다를 수 있습니다.'
        elif case.value('q4') in ('1', '2', '3', '4'):
            band = '1' if amount < 1000000 else '2' if amount < 5000000 else '3' if amount < 10000000 else '4'
            status = '공통점' if case.value('q4') == band else '차이점'
            user_text = display('q4')
            reason = '금액 구간만 비교했으며 정확한 금액 일치를 뜻하지 않습니다.'
        else:
            status, user_text, reason = '비교 불가', display('q4'), '정확한 금액 또는 금액 구간을 확인할 수 없습니다.'
        add('피해 금액·차용금', user_text, f'{amount:,}원 — {amount_note}', status, reason)
        add('약속', display('q6'), precedent['story'], reason='현재 설문은 약속의 종류만 수집합니다. 구체적인 표현·내용의 일치는 확인할 수 없습니다.')
        if identifier == '230819' and case.value('q6') == '1':
            rows[-1].update(status='공통점', reason='정해진 날짜의 변제 약속이라는 종류만 공통입니다. 구체적인 기한·표현은 비교하지 않습니다.')
        add('주요 쟁점', display('concern_1'), precedent['issues'], reason='사용자의 의혹과 법원의 판단 근거를 나란히 제시합니다. 같은 의혹 선택이 같은 사실의 입증을 뜻하지 않습니다.')
        add('약속 이행', display('q8'), '정해진 기일까지 미변제, 판결 시까지 차용금 미변제' if identifier == '230819' else '채무별 이행·변제 상태를 현재 설문의 선택지와 정확히 대응할 수 없음', reason='이자·다른 채무의 송금과 본건 원금 반환을 구별합니다. 약속 전체 이행과 피해 회복도 별개입니다.')
        if identifier == '230819' and case.value('q6') == '1' and case.value('q8') == '1' and case.value('recovery') == '1':
            rows[-1].update(status='공통점', reason='미이행·미회복 응답과 판결문의 미변제라는 범위만 공통입니다. 일부 이행은 이자·원금 구분이 없어 직접 대응하지 않습니다.')
        count = case.value('victim_count')
        add('피해자 수', display('victim_number') + '명이라고 답함' if count == '2' else display('victim_count'), '본문에서 다룬 해당 대여금의 피해자 1명', '공통점' if count == '1' else '차이점' if count == '2' else '비교 불가', '본건 대여금의 피해자 범위를 비교합니다. 피고인 수와 혼동하지 않습니다.')
        for key, label in [('recovery', '피해 회복'), ('settlement', '합의'), ('no_punishment', '처벌불원')]:
            court_text = precedent['recovery'] if key == 'recovery' else precedent['settlement'] if key == 'settlement' else '확인 불가 — 용서받지 못했다는 기재만으로 처벌불원 제출 여부를 확정하지 않음' if identifier == '230819' else '확인 불가'
            status = '비교 불가'
            if identifier == '230819' and key == 'recovery':
                status = '공통점' if case.value(key) == '1' else '차이점' if case.value(key) in ('2', '3', '5') else '비교 불가'
            if identifier == '230819' and key == 'settlement':
                status = '공통점' if case.value(key) == '1' else '차이점' if case.value(key) == '3' else '비교 불가'
            add(label, display(key), court_text, status, '공탁은 실제 수령액과 별개이며 합의는 전액 회복을 뜻하지 않습니다. 판결문 누락은 없음이 아닙니다.')
        add('증거·판단 근거', display('q7'), ' / '.join(precedent['court_findings']), reason='자료 보유 응답만으로 내용·진위·법원의 검토 결과를 확인할 수 없습니다.')
        result['cases'].append({**precedent, 'rows': rows})
    result['message'] = '검증된 대여금 판례 3건을 표시합니다. 유사도 순위·처벌 확률·예상 형량은 계산하지 않습니다. 사건 시점별 적용 법령의 일치는 별도 확인이 필요합니다.'
    return result
