"""Prewritten theft exchanges, built solely from active user-reported answers."""
from case_answers import load_case_answers
from theft_questionnaire import conflicts, derived, is_new

SPEAKERS = {'judge': '판사', 'prosecutor': '검사', 'defense': '변호인'}
STAGES = ('개정 안내', '소유·허락 공방', '목적·행동 공방', '자료 검토', '쟁점 정리', '재판 종료')


def precedent_links(case):
    v = case.value
    actions = set(v('t_q6') or [])
    permission = v('t_q3')
    links = {}
    explanation = derived(case.answers, '$explanation') == 'yes'
    if permission in ('3', '5') and explanation and '5' in (v('t_q8b') or []):
        links['171682'] = '허락 주장과 권리 확보 설명을 검토하는 참고 사례'
    if '6' in (v('t_q9') or []):
        links['128293'] = '상습성 판단에 관한 법리 참고'
    comparable_control = v('t_q2') in ('2', '4') and v('t_manager') in ('2', '3', '4', '5')
    if comparable_control and permission == '1' and {'2', '4'} <= actions and not actions & {'3', '5', '6'}:
        if v('t_b1') == '4' and v('t_b4') == '2':
            links['2012do1132'] = '다른 장소에 놓아둔 방식에 관한 제한적 비교'
        if (v('t_b1') == '3' and v('t_u') == '1'
                and v('t_b2') in ('1', '2') and explanation and v('t_q8b') == ['1']):
            links['87do1959'] = '일시 사용·원위치 반환에 관한 법리 참고'
    return links


PRECEDENT_LINES = {
    '171682': (
        ('prosecutor', '창원지법 2012노256은 허락받았다는 말과 진술 변경 경위·등록자료 등을 대조했습니다. 허락 주장을 받아들이지 않고 무죄 원심을 파기해 벌금 100만 원을 선고했지요.'),
        ('defense', '그 사건은 그 자료들이 뒷받침했습니다. 여기서도 허락이 없었다고 주장하려면 무엇이 그 설명과 다른지 보여 주셔야 합니다.'),
    ),
    '128293': (
        ('defense', '여러 차례라는 말로 상습성까지 정해진 건 아닙니다. 인천지법 2008노2839도 동종 전력 외에 간격·방법·건강 상태를 함께 봤습니다.'),
        ('prosecutor', '그 사건에서 상습성을 인정하지 않은 것은 맞습니다. 하지만 절도행위는 유죄로 보고 징역 6개월을 선고했습니다. 반복성의 문제와 개별 행위는 나눠야지요.'),
    ),
    '2012do1132': (
        ('prosecutor', '대법원 2012도1132도 사용 후 다른 곳에 알리지 않고 놓아둔 경위를 중요하게 봐 무죄판결을 파기환송했습니다. 시간만 짧다고 끝낼 문제는 아닙니다.'),
        ('defense', '그 사건의 구체적인 사용·유기 경위가 판단 근거였지요. 다른 장소라는 말만으로 같은 사정이라고 볼 수는 없습니다. 파기환송도 최종 형량을 선고한 것은 아닙니다.'),
    ),
    '87do1959': (
        ('defense', '대법원 87도1959는 도장을 사용한 뒤 곧 제자리에 넣어둔 사정에서 절도 무죄 판단을 유지했습니다. 반환 경위를 빼고 목적을 판단할 수는 없습니다.'),
        ('prosecutor', '그 사건은 가치 소모와 반환 경위를 함께 봤습니다. 여기서도 겉으로 변화가 없다는 답변만으로 경제적 가치가 소모되지 않았다고 정할 수는 없습니다.'),
    ),
}


def build_theft_trial(pages):
    result = {'supported': False, 'reason': '', 'lines': [], 'summary': [],
              'stages': STAGES, 'precedents': {}, 'cited': []}
    if not is_new(pages.get('1', {})):
        texts = (
            ('judge', '이전 설문 기록으로 진행하는 가상재판입니다. 새 문항에서 수집하는 설명을 덧붙이지 않고 핵심 쟁점만 살펴보겠습니다. 실제 판결은 아닙니다.'),
            ('prosecutor', '물건을 가져갈 권한이 있었는지부터 살펴야 합니다. 소유와 허락은 각각 어떤 근거로 확인할 수 있습니까?'),
            ('defense', '그 근거가 중요합니다. 허락이나 권한이 없었다고 먼저 정해 놓고 경위를 맞춰서는 안 됩니다.'),
            ('prosecutor', '권한뿐 아니라 이후 행동이 가져갈 때의 목적을 뒷받침하는지도 살펴야 하지요.'),
            ('defense', '그 행동도 사건 기록으로 확인해야 합니다. 일반적인 가능성을 이 사건의 사실처럼 말해서는 안 됩니다.'),
            ('judge', '소유·허락과 사용·반환의 경위를 나눠 살펴야 한다는 점을 정리하겠습니다.'),
            ('judge', '이상으로 공방을 마치겠습니다. 결과지에서 실제 판례의 판단과 이 기록만으로 비교할 수 없는 부분을 확인해 보십시오.'),
        )
        result['supported'] = True
        result['legacy'] = True
        result['lines'] = [dict(stage=0 if i == 0 else 5 if i == len(texts)-1 else 1,
                                speaker=speaker, name=SPEAKERS[speaker], text=text, inputs=[])
                           for i, (speaker, text) in enumerate(texts)]
        result['summary'] = ['과거 설문의 원문은 보존하며 새 Q2·Q6·Q8·Q9의 의미로 바꾸지 않았습니다.',
                             '미수집된 설명과 반환 경위를 생성하지 않은 공통 쟁점 공방입니다.']
        return result
    case = load_case_answers('theft', pages)
    if conflicts(case.answers):
        result['reason'] = '수량·금액의 구간과 정확한 값을 확인한 뒤 진행해 주세요.'
        return result
    result['supported'] = True
    v = case.value
    actions = set(v('t_q6') or [])
    route = derived(case.answers, '$route')
    links = precedent_links(case)
    result['precedents'] = links
    topics = []

    def say(stage, speaker, text, *inputs, precedent_id=None):
        line = dict(stage=stage, speaker=speaker, name=SPEAKERS[speaker], text=text, inputs=list(inputs))
        if precedent_id:
            line['precedent_id'] = precedent_id
        result['lines'].append(line)

    def exchange(stage, texts, *inputs):
        for speaker, text in zip(('prosecutor', 'defense', 'prosecutor', 'defense'), texts):
            say(stage, speaker, text, *inputs)

    say(0, 'judge', '지금부터 입력한 진술을 바탕으로 절도 사건의 쟁점을 살펴보겠습니다. 실제 재판이나 판결은 아닙니다.')
    ownership = v('t_q2')
    if ownership in ('1', '3', '5'):
        exchange(1, (
            '먼저 소유와 관리를 나눠 보겠습니다. 자기 물건이라는 설명만으로 가져간 경위가 모두 설명됩니까?',
            '반대로 가져갔다는 말만으로 다른 사람의 소유라고 할 수도 없습니다. 소유관계부터 확인하시죠.',
            '그래서 누가 소유하고, 당시 누가 관리했는지를 따지는 겁니다. 둘이 같은 문제는 아닙니다.',
            '그 구분에는 동의합니다. 소유와 관리가 정리되지 않은 부분을 절도라는 결론으로 먼저 채워서는 안 됩니다.',
        ), 't_q2', 't_manager')
        topics.append('소유관계와 당시 관리')
    elif v('t_manager') == '1':
        say(1, 'judge', '가져간 사람이 이미 관리하던 물건이라는 응답입니다. 새로 가져간 경위와 기존 보관 관계를 구분하겠습니다.', 't_manager')
        topics.append('기존 보관 관계와 가져간 경위')

    permission = v('t_q3')
    scopes = set(v('t_p2') or [])
    storage_sale = permission in ('2', '3') and '3' in scopes and '3' in actions and '4' not in scopes
    if storage_sale:
        exchange(1, (
            '보관을 허락했다는 응답입니다. 그 허락이 판매까지 포함했습니까?',
            '포함했다고 주장하는 게 아닙니다. 실제로 어디까지 허락했는지 확인해야 한다는 겁니다.',
            '그렇다면 보관 허락을 판매 권한의 근거로 삼을 수는 없겠군요. 처분할 권한은 따로 살펴야 합니다.',
            '그렇습니다. 다만 권한이 없었다는 결론도 허락의 내용과 허락한 사람의 권한을 근거로 내려야 합니다.',
        ), 't_q3', 't_p1', 't_p2', 't_p3', 't_q6')
    elif permission in ('2', '3'):
        exchange(1, (
            '허락이 있었다면 누가 어떤 행동까지 허락했는지 보겠습니다. 허락이라는 말 하나로 끝낼 수는 없습니다.',
            '그렇다고 허락을 받았다는 설명을 없는 것처럼 다뤄서도 안 됩니다. 그 범위와 실제 행동을 비교해야지요.',
            '맞습니다. 가져가는 허락과 사용·처분하는 허락이 같았는지를 묻는 겁니다.',
            '같았는지도, 달랐는지도 근거가 필요합니다. 선택되지 않은 제한까지 덧붙여서는 안 됩니다.',
        ), 't_q3', 't_p1', 't_p2', 't_p3')
    elif permission == '1':
        exchange(1, (
            '허락 없이 가져갔다는 진술입니다. 물건을 가져갈 근거가 무엇이었는지 따져야 합니다.',
            '허락 여부는 중요합니다. 하지만 그 답변만으로 소유관계와 당시 목적까지 밝혀진 것은 아닙니다.',
            '그러니 가져간 뒤 무엇을 했는지도 보자는 겁니다. 허락 문제와 분리해 없던 일로 할 수는 없지요.',
            '분리해 살피자는 것이지 무시하자는 게 아닙니다. 각 사정이 무엇을 뒷받침하는지 보여 주십시오.',
        ), 't_q3', 't_q2')
    elif permission == '5':
        exchange(1, (
            '허락에 관한 설명이 서로 다릅니다. 어떤 설명이 실제 경위와 맞는지 가려야 합니다.',
            '설명이 다르다는 사실이 곧 허락이 없었다는 증명은 아닙니다.',
            '그렇다고 어느 한쪽 설명을 그대로 받아들일 수도 없지요. 설명의 출처와 허락할 권한을 함께 봐야 합니다.',
            '그 근거를 각각 보시죠. 다른 사람에게 전해 들은 말과 직접 확인한 내용을 합쳐서는 안 됩니다.',
        ), 't_q3', 't_p3')
    else:
        say(1, 'judge', '허락 여부는 특정되지 않았습니다. 허락이 없었다는 전제를 세우지 않고 이후 행동을 보겠습니다.', 't_q3')
    topics.append('허락 여부와 범위')

    explanation = derived(case.answers, '$explanation') == 'yes'
    purpose = v('t_q8b') or []
    if explanation and purpose and not set(purpose) & {'7', '8', '9'}:
        source = '작성자가 가져간 당사자로서 밝힌 설명' if '3' in (v('t_role') or []) else {
            '1': '당사자에게 직접 들었다는 설명', '2': '자료 원문에서 봤다는 설명', '3': '다른 사람에게 전해 들었다는 설명',
        }[v('t_source')]
        labels = case.states['t_q8b']['display']
        say(2, 'judge', f'{source}은 {labels}입니다. 실제 목적이 입증됐다는 뜻으로 받아들이지는 않겠습니다.', 't_role', 't_source', 't_q8b')
        if purpose == ['1'] and route == 'return' and v('t_b1') in ('3', '4'):
            exchange(2, (
                '잠깐 사용하려 했다는 설명입니다. 그런데 돌려놓은 방식까지 함께 살펴야 하지 않습니까?',
                '그 방식은 따져야 합니다. 그렇다고 잠깐 사용하려 했다는 설명과 반드시 모순되는 것은 아닙니다.',
                '시간만 짧다고 끝낼 수도 없습니다. 어디에 놓았고 알렸는지도 목적을 판단할 사정 아닙니까?',
                '함께 보되, 놓아둔 방식 하나로 처음 목적을 확정해서는 안 됩니다.',
            ), 't_source', 't_q8b', 't_b1', 't_b4')
        elif purpose == ['5']:
            exchange(2, (
                '받을 돈이나 권리를 확보하려 했다는 설명입니다. 그 권리가 이 물건을 가져갈 권한까지 주는 겁니까?',
                '권리가 있다는 말만으로 가져갈 권한이 생긴다고 주장하는 게 아닙니다. 합의나 허락의 내용을 봐야지요.',
                '그렇다면 받을 돈이 있다는 설명만으로 무단 반출이 정당해지는 것은 아니겠군요.',
                '반출 권한이 없었다는 결론도 별도로 따져야 합니다. 채권의 존재와 물건에 대한 권한을 나눠 보십시오.',
            ), 't_q8b', 't_q3')
        else:
            say(2, 'prosecutor', '밝힌 목적과 실제로 했다는 행동을 각각 보겠습니다. 말한 목적만으로 행동이 모두 설명되지는 않습니다.', 't_q8b', 't_q6')
            say(2, 'defense', '반대로 행동의 명칭만으로 목적이 거짓이었다고 할 수도 없습니다. 여러 설명이 있다면 각각의 범위부터 나눠야 합니다.', 't_q8b', 't_q6')
        topics.append('밝힌 목적과 실제 행동의 관계')
    if explanation and v('t_q8a') in ('1', '2', '3', '4'):
        say(2, 'judge', '소유에 관한 인식과 가져간 목적은 다른 항목입니다. 어느 한쪽 설명을 다른 쪽의 인정으로 넓히지 않겠습니다.', 't_q8a', 't_q8b')

    if route == 'mixed':
        say(2, 'judge', '가져간 사람의 반환과 소유자·관리자의 회수가 함께 선택됐습니다. 서로 다른 물건이나 시점일 수 있으니 하나의 반환 경위로 합치지 않겠습니다.', 't_q6')
    elif route == 'recover':
        say(2, 'prosecutor', '소유자나 관리자가 직접 회수했다는 응답입니다. 가져간 사람이 스스로 돌려준 경우와는 구분해야 합니다.', 't_q6')
        say(2, 'defense', '그렇습니다. 다만 회수됐다는 경위만으로 가져갈 때의 목적까지 입증되지는 않습니다.', 't_q6')
    elif route == 'return':
        say(2, 'judge', '가져간 사람이 돌려주거나 돌려놓았다는 응답입니다. 반환 사실과 그 방법을 나눠 살피겠습니다.', 't_q6', 't_b1')
        if v('t_b3') == '2':
            say(2, 'defense', '일부만 돌아왔다는 응답입니다. 전부 반환한 것으로도, 아무것도 돌아오지 않은 것으로도 말해서는 안 됩니다.', 't_b3')
    if '3' in actions and not storage_sale:
        say(2, 'prosecutor', '판매·양도했다는 응답은 처분 권한을 따질 이유가 됩니다. 누가 어떤 권한으로 처분했는지 살펴야 합니다.', 't_q6')
        say(2, 'defense', '판매·양도라는 말만으로 권한이 없었다는 결론이 나오지는 않습니다. 보관·사용·반환도 선택됐다면 같은 물건의 연속 행동인지부터 구분해야 합니다.', 't_q6')
    if v('t_u') in ('2', '3'):
        say(2, 'prosecutor', '상태가 달라졌다는 응답도 있습니다. 사용 과정과 어떤 관련이 있는지 확인해야 합니다.', 't_u')
        say(2, 'defense', '관련성을 확인하기 전부터 그 변화가 이 행동 때문에 생겼다고 단정하지는 마십시오.', 't_u')
    if route != 'none':
        topics.append('반환·회수의 경위')

    # At most one connected precedent exchange; all four remain available in the report.
    for key in ('171682', '2012do1132', '87do1959', '128293'):
        if key in links:
            for speaker, text in PRECEDENT_LINES[key]:
                say(2, speaker, text, 't_q3', 't_q6', 't_q8b', 't_q9', 't_b1', 't_b4', precedent_id=key)
            result['cited'].append(key)
            break
    if case.materials:
        labels = ' · '.join(m['label'] for m in case.materials)
        say(3, 'prosecutor', f'보유하거나 확인할 수 있다고 답한 자료는 {labels}입니다. 허락과 실제 행동 중 무엇을 보여주는지 나눠 봐야 합니다.', 't_q7')
        say(3, 'defense', '그 자료에 어떤 내용이 담겼는지는 아직 제시되지 않았습니다. 자료 이름으로 어느 쪽 설명이 맞는지 대신 정할 수는 없지요.', 't_q7')
    else:
        message = {
            'none': '자료가 없다고 답했습니다. 다른 곳에도 증거가 없다는 결론으로 넓히지는 않겠습니다.',
            'unknown': '자료 보유 여부는 모른다는 응답입니다. 자료가 없다고 취급하지 않겠습니다.',
            'unanswered': '자료에 관한 답변은 비어 있습니다. 어느 자료가 있다는 전제도 세우지 않겠습니다.',
        }[case.states['t_q7']['state']]
        say(3, 'judge', message, 't_q7')
    if set(v('t_q9') or []) & {'1', '2', '3', '4', '5', '6'}:
        say(4, 'judge', '추가 상황도 선택돼 있습니다. 단순한 반복·인원·시간 표현만으로 상습성이나 다른 죄명을 정하지 않고, 구체적인 요건을 따로 확인해야 합니다.', 't_q9')
    topics = list(dict.fromkeys(topics))
    result['summary'] = [f'공방에서 살핀 쟁점: {" / ".join(topics)}.',
                         '사용자의 설명·보유 자료 응답과 법원이 인정한 판례의 사실은 서로 구분했습니다.',
                         '유죄·무죄나 예상 처벌을 판단하지 않았습니다.']
    say(4, 'judge', f'오늘 살핀 핵심은 {", ".join(topics[:2])}입니다. 각 사정을 나눠 확인한 뒤 함께 평가해야겠습니다.')
    say(5, 'judge', '이상으로 공방을 마치겠습니다. 결과지에서 실제 판례는 어떤 근거로 판단했는지 확인하고, 이 사건과 무엇이 다른지 살펴보십시오.')
    return result
