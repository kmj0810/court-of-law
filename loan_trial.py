"""Prewritten educational scenes assembled from active, user-reported answers."""
from case_answers import load_case_answers

STAGES = ('개정 안내', '핵심 쟁점 공방', '보유 자료 검토', '이행·반환 공방', '쟁점 정리', '재판 종료')
SPEAKERS = {'judge': '판사', 'prosecutor': '검사', 'defense': '변호인'}

# Reviewed against the three stored official judgments; these are fictional advocates' summaries, not transcripts.
PRECEDENT_EXCHANGES = {
    '230819': (
        ('prosecutor', '대구지법 2019노4467도 말만 보지는 않았습니다. 문자와 당시 재정 사정을 살펴 기망을 인정했고, 피고인별 벌금 500만 원·300만 원을 유지했습니다.'),
        ('defense', '그렇다면 그 사건처럼 설명과 자료가 맞물리는지를 보여 주십시오. 판결이 하나 있다는 것만으로 우리 사건의 빈틈이 메워지지는 않습니다.'),
    ),
    '164920': (
        ('prosecutor', '서울서부지법 2009고단2310에서는 담보 부동산을 처분할 권한부터 없었습니다. 갚을 의사와 능력도 없었다고 인정해 징역 1년을 선고했지요.'),
        ('defense', '그 권한 부재가 이 사건에서도 확인됐습니까? 다른 사건의 확정 전과가 있던 사례이기도 합니다. 같은 근거 없이 형량만 가져올 수는 없습니다.'),
    ),
    '194869': (
        ('defense', '못 갚았다는 결과만 보실 겁니까? 대법원 2012도14516은 반복 거래·이자 송금, 빌려준 사람이 알던 상대의 자금 사정도 봤습니다. 적극적인 기망을 뒷받침할 증거가 부족해 유죄 부분을 파기환송했지요.'),
        ('prosecutor', '파기환송은 무죄 확정이 아닙니다. 그 사건의 입증 부족이 곧 이 사건의 입증 부족입니까? 처음 어떤 말을 했는지부터 따져야 합니다.'),
    ),
}


def build_loan_trial(pages):
    case = load_case_answers('fraud', pages)
    result = {'supported': False, 'reason': '', 'lines': [], 'summary': [], 'stages': STAGES}
    if case.value('q1') != '1':
        result['reason'] = '이번 가상재판은 대여금 거래만 지원합니다. 다른 거래는 사건 요약서에서 입력한 기록을 확인할 수 있습니다.'
        return result
    if case.schema_version != 2 or case.value('case_role') != '1':
        result['reason'] = '돈을 건넨 쪽의 거래 당사자 경로를 우선 지원합니다. 과거 답변의 작성자 입장은 추정하지 않으므로 질문지에서 입장을 확인해 주세요.'
        return result
    result['supported'] = True
    value = case.value

    def say(stage, speaker, text, *inputs, precedent_id=None):
        result['lines'].append({'stage': stage, 'speaker': speaker, 'name': SPEAKERS[speaker],
                                'text': text, 'inputs': list(inputs)})
        if precedent_id is not None:
            result['lines'][-1]['precedent_id'] = precedent_id

    def exchange(stage, opening, reply, counter, response, *inputs):
        for speaker, text in zip(('prosecutor', 'defense', 'prosecutor', 'defense'),
                                 (opening, reply, counter, response)):
            say(stage, speaker, text, *inputs)

    say(0, 'judge', '지금부터 대여금 사건의 쟁점을 살펴보겠습니다. 교육용 가상재판이며 실제 판결은 아닙니다.')
    say(0, 'judge', '검사는 의혹을 제기하고, 변호인은 그 근거를 따져 주십시오. 밝혀지지 않은 피고인의 입장은 대신 말하지 않겠습니다.')
    transfer = value('q3')
    before_due = value('q8') == '4'
    concern = set(value('concern_1') or [])
    specific_concern = bool(concern & {'1', '2', '3'})
    performance = value('q8')
    recovery = value('recovery')
    conflicting_scope = (performance == '1' and recovery in ('2', '3', '5')) or (performance == '3' and recovery in ('1', '2', '5'))
    precedent_id = None
    if transfer in ('1', '3') and not conflicting_scope:
        if concern & {'1', '2'}:
            # Shared issue only: neither the evidence nor sentencing factors are matched.
            precedent_id = '230819'
        elif concern == {'4'} and value('q6') == '1' and performance == '1' and recovery == '1':
            # Legal distinction only, not a factual match to the remanded case.
            precedent_id = '194869'
    # The combined collateral/guarantee answer cannot establish the property-right issue in 164920.

    def cite_precedent(stage):
        for speaker, text in PRECEDENT_EXCHANGES[precedent_id]:
            say(stage, speaker, text, 'q3', 'q6', 'concern_1', 'q8', 'recovery', precedent_id=precedent_id)

    if transfer in ('1', '3'):
        say(1, 'prosecutor', '돈을 빌려줬다는 진술부터 보겠습니다. 핵심은 그때 어떤 설명을 믿고 돈을 건넸느냐입니다.', 'q3')
    elif transfer == '4':
        say(1, 'judge', '돈이나 물건을 건네지 않았다고 답했습니다. 이미 돈을 받아 간 상황을 전제로 따지지는 않겠습니다.', 'q3')
    else:
        say(1, 'judge', '금전 전달부터 불분명하군요. 돈을 받았다고 가정하지 말고, 어떤 설명이 있었는지 살펴보겠습니다.', 'q3')
    if '1' in concern:
        exchange(1, '갚을 수 있는 사정에 관한 설명을 문제 삼고 있습니다. 그 설명이 돈을 빌려주게 한 근거였다면 따져야 합니다.',
                 '믿게 했다는 것과 거짓이었다는 것은 다릅니다. 당시 설명이 실제 자금 사정과 어떻게 달랐습니까?',
                 '그러니 그 차이를 보자는 겁니다. 단순한 상환 약속인지, 갚을 능력을 믿게 한 설명인지가 중요합니다.',
                 '설명 내용부터 짚으시죠. 갚지 못할 수 있다는 가능성과, 처음부터 거짓말했다는 증명은 별개입니다.', 'concern_1')
    elif '2' in concern:
        exchange(1, '돈의 사용 목적에 관한 설명을 문제 삼고 있습니다. 그 설명이 거래를 결정하게 했다면 그냥 넘길 수 없습니다.',
                 '하지만 실제로 다른 곳에 썼다는 사실은 아직 없지 않습니까?',
                 '그래서 용도 설명이 사실이었는지, 그 말을 믿고 돈을 건넸는지를 함께 따져야 합니다.',
                 '두 가지 모두 근거가 있어야지요. 용도를 믿었다는 말이 곧 용도가 거짓이었다는 증명은 아닙니다.', 'concern_1')
    elif '3' in concern:
        exchange(1, '담보나 보증에 관한 설명이 문제로 제시됐습니다. 돈을 빌려주는 판단을 좌우한 말이었다면 중요합니다.',
                 '담보와 보증부터 구분하시죠. 어떤 설명이었는지도 모른 채 없었다거나 효력이 없었다고 할 수는 없습니다.',
                 '없었다고 단정하는 게 아닙니다. 설명한 내용과 실제 권리 관계가 같았는지를 따져보자는 겁니다.',
                 '그렇다면 어떤 담보나 보증을 말하는지부터 밝히십시오. 설명이 의심스럽다는 말만으로 권한이나 효력이 없었다고 볼 수는 없습니다.', 'concern_1')
    elif concern == {'10'}:
        say(1, 'judge', '문제 삼는 설명이나 행동은 없다고 답했습니다. 새 의혹을 보태지 않고 거래 상태만 보겠습니다.', 'concern_1')
    elif not concern or concern & {'9', '11'}:
        say(1, 'judge', '어떤 설명이 문제인지는 특정되지 않았군요. 빈자리를 새 의혹으로 채우지는 않겠습니다.', 'concern_1')
    elif value('q6') == '5':
        say(1, 'judge', '구체적인 약속은 없었다고 답했습니다. 그럼 약속 위반을 만들어 따질 수는 없겠군요.', 'q6')
    elif before_due:
        exchange(1, '처음 설명이 사실이었는지는 기한과 별도로 따질 수 있습니다.',
                 '그렇지만 아직 이행 기한 전입니다. 연체를 전제로 추궁해서는 안 됩니다.',
                 '연체를 주장하는 게 아닙니다. 거래 당시 설명이 판단에 어떤 영향을 줬는지를 묻는 겁니다.',
                 '그 설명을 먼저 짚으시죠. 앞으로 약속을 어길 것이라는 예상이 그 근거가 될 수는 없습니다.', 'q8')
    else:
        exchange(1, '약속이 어떻게 이행됐는지 보겠습니다. 처음 설명을 살필 단서가 되는지도 따져야 합니다.',
                 '결과에서 단서를 찾겠다는 겁니까? 그 결과만으로 처음부터 속였다고 몰아가서는 안 됩니다.',
                 '그러니 둘을 나눠 보자는 겁니다. 처음 설명과 뒤의 이행 과정을 함께 봐야지요.',
                 '함께 보되, 뒤의 결과로 앞의 거짓말을 대신 증명해서는 안 됩니다.', 'q6', 'q8')
    if len(concern & {'1', '2', '3'}) > 1:
        say(1, 'judge', '여러 설명을 문제 삼고 있군요. 각각 무엇이 달랐다는 것인지 나눠 봅시다.', 'concern_1')
    if precedent_id == '230819':
        cite_precedent(1)
    materials = case.materials
    if materials:
        labels = ' · '.join(m['label'] for m in materials)
        say(2, 'prosecutor', f'보유한다고 답한 자료는 {labels}입니다. 당시 설명과 금전 전달을 각각 뒷받침하는지 보겠습니다.', 'q7')
        say(2, 'defense', '자료 이름만으로는 부족합니다. 실제로 어떤 내용이 담겼습니까?', 'q7')
        say(2, 'prosecutor', '그 내용을 따져야지요. 돈이 오간 사실과 그때 한 설명은 증명할 대상이 다릅니다.', 'q7')
        if len(materials) > 1:
            say(2, 'defense', '그렇다면 자료끼리도 맞춰 봐야 합니다. 여러 자료가 서로 일치한다고 미리 가정할 수는 없지요.', 'q7')
        else:
            say(2, 'defense', '송금 사실을 보여주는 자료인지, 당시 설명까지 보여주는 자료인지 구분해야지요. 담기지 않은 내용은 근거로 쓸 수 없습니다.', 'q7')
    else:
        state = case.states['q7']['state']
        evidence_lines = {
            'none': '보유 자료가 없다고 답했습니다. 다만 다른 곳에도 증거가 없다고 결론낼 수는 없습니다.',
            'unknown': '자료를 보유하는지 모른다고 답했습니다. 지금은 자료가 없다는 전제로도 진행할 수 없겠군요.',
            'legacy_none_or_unknown': '자료가 없다는 것인지, 보유 여부를 모른다는 것인지 구분되지 않습니다. 그 차이를 남겨 두겠습니다.',
            'unanswered': '자료에 관한 답변은 없군요. 자료가 없다고 판단할 근거도 없습니다.',
        }
        say(2, 'judge', evidence_lines[state], 'q7')
    if conflicting_scope:
        say(3, 'judge', '약속 이행과 피해 회복이 같은 범위를 뜻하는지 불분명합니다. 약속의 이행과 실제 반환을 나눠 봅시다.', 'q8', 'recovery')
    elif before_due:
        say(3, 'judge', '아직 약속 이행 기한 전입니다. 연체나 기한 위반을 전제로 하지는 않겠습니다.', 'q8')
    elif value('q6') == '5':
        say(3, 'judge', '구체적인 약속이 없었다면, 무엇을 이행한다는 뜻이었습니까? 먼저 그 범위를 구분해야겠습니다.', 'q6', 'q8')
    elif performance == '1':
        say(3, 'prosecutor', '약속이 전혀 이행되지 않았다는 응답입니다. 처음 설명과 지금의 결과가 왜 달라졌는지 따져야 합니다.', 'q8')
        say(3, 'defense', '그 차이는 따져야지요. 그렇지만 그 결과가 처음부터 이행할 생각이 없었다는 증명은 아닙니다.', 'q8')
    elif performance == '2':
        say(3, 'judge', '약속이 일부 이행됐다고 답했습니다. 이자 지급인지 원금 반환인지는 나눠서 보겠습니다.', 'q8')
    elif performance == '3':
        say(3, 'judge', '약속이 전부 이행됐다고 답했습니다. 그렇다면 미이행이 아니라 거래 당시의 설명에 집중해야겠군요.', 'q8')
    else:
        say(3, 'judge', '이행 상태가 불분명합니다. 기한이 지났거나 약속을 어겼다고 가정할 수는 없습니다.', 'q8')
    if recovery in ('2', '5'):
        returned = '일부를 실제로 돌려받았다는' if recovery == '2' else '실제로 돌려받은 것이 있다는'
        say(3, 'prosecutor', f'{returned} 진술입니다. 그렇다고 처음 설명까지 사실이었다고 볼 수는 없습니다.', 'recovery')
        say(3, 'defense', '반대로 반환이 있었다는 점도 빼놓지 마십시오. 당시 의사와 능력을 보려면 실제 이행 과정도 함께 봐야 합니다.', 'recovery')
        result['summary'].append('일부 또는 실제 반환이 있다는 응답을 반영했습니다. 정확한 원금 회복 범위는 별도 확인이 필요합니다.')
    elif recovery == '3':
        say(3, 'judge', '전부 돌려받았다고 답했습니다. 회복되지 않은 피해가 남아 있다는 전제로는 따지지 않겠습니다.', 'recovery')
        result['summary'].append('전부 회복됐다는 사용자 응답과 거래 당시 설명의 문제를 구분했습니다.')
    elif recovery == '1':
        say(3, 'judge', '돌려받은 것이 없다고 답했습니다. 이 반환 상태만으로 거래 당시의 의도까지 결론내리지는 않겠습니다.', 'recovery')
        result['summary'].append('반환이 없다는 사용자 응답은 거래 당시의 의도와 별개로 정리했습니다.')
    elif recovery == '4':
        say(3, 'judge', '실제 받은 것은 없지만 공탁이 있었다고 답했습니다. 공탁과 실제 수령은 구분하겠습니다.', 'recovery')
    if precedent_id == '194869':
        cite_precedent(3)
    if transfer not in ('1', '3'):
        say(4, 'judge', '금전 전달은 확인되지 않았습니다. 이미 돈을 받았다는 전제는 빼고, 어떤 설명이 있었는지 살펴야겠습니다.', 'q3')
    elif concern == {'10'}:
        say(4, 'judge', '문제 삼는 설명이나 행동은 없다는 답변입니다. 새로 속임수를 가정할 수는 없겠군요.', 'concern_1')
    elif specific_concern:
        say(4, 'prosecutor', '검찰이 묻는 건 처음 설명입니다. 사실과 달랐는지, 그 말 때문에 돈을 건넸는지 밝혀야 합니다.', 'concern_1', 'q3')
        say(4, 'defense', '그 두 고리가 아직 밝혀지지 않았습니다. 의심만으로 연결할 수는 없지요.', 'concern_1')
        say(4, 'judge', '쟁점은 처음 설명의 진위와 거래 결정에 미친 영향입니다. 뒤의 이행 과정과 함께 살펴야겠습니다.', 'concern_1', 'q8')
    elif value('q6') == '5':
        say(4, 'judge', '구체적인 약속은 없었다고 답했습니다. 무엇을 이행한다는 뜻이었는지 모르는 채 약속 위반부터 말할 수는 없습니다.', 'q6', 'q8')
    else:
        say(4, 'judge', '오늘의 쟁점은 처음 설명과 이후 이행 과정을 구분해 살피는 데 있습니다. 약속의 이행 상태만으로 거래 당시의 의도까지 판단하지는 않겠습니다.', 'q6', 'q8')
    if before_due:
        result['summary'].append('아직 기한 전이므로 연체나 기한 위반을 전제로 삼지 않았습니다.')
    result['summary'].append('거래 당시 설명, 이후 이행, 보유 자료의 실제 내용은 각각 구분해서 확인할 쟁점입니다.')
    result['summary'].append('실제 유죄·무죄나 형량을 판단하지 않았습니다. 판례의 자세한 판단 이유와 선고 결과는 재판 결과지에서 별도로 비교할 수 있습니다.')
    say(5, 'judge', '이상으로 공방을 마치겠습니다. 결과지에서 실제 판례의 판단 이유와 실제 선고 결과를 확인하고, 이 사건과 무엇이 다른지 살펴보십시오.')
    return result
