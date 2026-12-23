"""Prewritten intimidation exchanges with no generated quotations or verdicts."""
from case_answers import load_case_answers
from intimidation_questionnaire import is_new

SPEAKERS = {'judge':'판사','prosecutor':'검사','defense':'변호인'}
STAGES = ('개정 안내','표현·전달 공방','맥락·자료 공방','절차 검토','쟁점 정리','재판 종료')


def response_conflicts(case):
    # A disagreement about meaning is not itself a logically impossible answer pair.
    return case.value('h_receipt') == '3' and case.value('h_q9') == '1'


def precedent_links(case):
    v = case.value
    types = set(v('h_q1') or [])
    if not types or types & {'6','7','8'} or v('h_q9') not in ('1','2','3'):
        return {}
    if v('h_receipt') != '1' or response_conflicts(case):
        return {}
    methods = set(v('h_q2') or [])
    content = set(v('h_material_content') or [])
    context_record = v('h_material_source') == '1' and {'1','2'} <= content
    links = {}
    if (context_record and '1' in methods and v('h_q5') == '5'
            and v('h_q6') in ('3','4') and v('h_q8') == '3'):
        links['182937'] = '거친 표현과 전후 맥락의 종합 판단에 관한 법리 참고'
    if (context_record and '3' in types and '2' in methods
            and v('h_q5') == '2' and v('h_q3') == '3'):
        links['2010do1017'] = '제3자에 대한 불이익 고지와 당사자 관계에 관한 법리 참고'
    verified_procedure = v('h_proc_source') == '2' or (v('h_role') == '1' and v('h_proc_source') == '1')
    if (v('h_procedure') == '1' and v('h_proc_when') == '1'
            and verified_procedure and v('h_special') == ['6']):
        links['225851'] = '처벌불원 의사의 내용·시점을 확인할 필요에 관한 절차 참고'
    return links


PRECEDENT_LINES = {
    '182937': (
        ('defense','청주지법 2016노69는 말만 떼어 보지 않았습니다. 억울함을 토로한 경위와 대화 분위기 등을 살펴 원심을 파기하고 무죄를 선고했지요.'),
        ('prosecutor','그 사건에서 어떤 내용과 상황이 인정됐는지가 중요합니다. 거친 표현이거나 반응이 없었다는 이유 하나로 여기서도 같은 결론을 낼 수는 없습니다.'),
    ),
    '2010do1017': (
        ('prosecutor','대법원 2010도1017에서는 회사에 불이익을 주겠다는 고지가 임원 개인에 대한 협박이 될 수 있다고 보아 상고를 기각했습니다. 직접 그 사람의 몸을 해치겠다는 말만 문제 되는 것은 아니지요.'),
        ('defense','그 사건은 임원과 회사의 관계, 책임 추궁을 피하려던 경위까지 살폈습니다. 제3자를 언급했다는 공통점만으로 그 관계와 목적까지 같다고 볼 수는 없습니다.'),
    ),
    '225851': (
        ('defense','대법원 2019도10678은 피해자 변호사가 낸 처벌불원서의 효력을 제대로 살피지 않은 원심을 파기환송했습니다. 의사표시의 내용과 시점도 빠뜨릴 수 없지요.'),
        ('prosecutor','그 판결도 곧바로 무죄나 공소기각을 선고한 것은 아닙니다. 이 사건에서도 누가 어떤 뜻을 언제 표시했는지, 적용되는 사건 유형부터 확인해야 합니다.'),
    ),
}


def build_intimidation_trial(pages):
    result = dict(supported=True,reason='',lines=[],summary=[],stages=STAGES,precedents={},cited=[])
    def say(stage,speaker,text,*inputs,precedent_id=None):
        line = dict(stage=stage,speaker=speaker,name=SPEAKERS[speaker],text=text,inputs=list(inputs))
        if precedent_id:
            line['precedent_id'] = precedent_id
        result['lines'].append(line)
    def exchange(stage,texts,*inputs):
        for speaker,text in zip(('prosecutor','defense','prosecutor','defense'),texts):
            say(stage,speaker,text,*inputs)
    if not is_new(pages.get('1',{})):
        result['legacy'] = True
        say(0,'judge','이전 협박 설문 기록으로 진행하는 가상재판입니다. 수집하지 않은 실제 발언을 덧붙이지 않고 공통 쟁점을 살펴보겠습니다. 실제 판결은 아닙니다.')
        exchange(1,(
            '어떤 불이익을 알렸고 상대방에게 어떻게 전해졌는지부터 살펴야 합니다.',
            '거친 말이었다는 설명만으로 구체적인 해를 알렸다고 볼 수는 없습니다. 앞뒤 맥락도 필요하지요.',
            '반대로 상대방이 대수롭지 않게 여겼다는 이유만으로 표현의 위험성을 지울 수도 없습니다.',
            '그렇습니다. 실제 표현과 경위를 확인하되, 기록에 없는 말을 채워 넣어서는 안 됩니다.',
        ))
        result['summary'] = ['과거 답변을 새 선택지의 의미로 바꾸지 않고 표현·전달·맥락을 구분했습니다.']
        say(5,'judge','이상으로 공방을 마치겠습니다. 결과지에서 실제 판례의 판단 이유와 결과를 확인해 보십시오.')
        return result

    case = load_case_answers('intimidation',pages); v = case.value
    types = set(v('h_q1') or []); methods = set(v('h_q2') or [])
    specified = bool(types) and not types & {'6','7','8'}
    conflict = response_conflicts(case)
    topics = ['표현의 내용과 전달 경위']
    say(0,'judge','입력한 진술을 바탕으로 협박 사건의 쟁점을 살펴보겠습니다. 실제 재판이나 판결은 아닙니다.')
    if specified:
        say(1,'prosecutor','문제 삼는 내용은 ‘'+case.states['h_q1']['display']+'’입니다. 불쾌한 표현을 넘어 어떤 해를 알렸다는 것인지 살펴보겠습니다.','h_q1')
        say(1,'defense','그것은 표현의 종류에 관한 진술입니다. 실제로 어떤 뜻이 전달됐는지와 당시 경위까지 보셔야지요.','h_q1','h_receipt')
    else:
        say(1,'judge','표현이 없거나 내용을 특정하기 어렵다는 응답입니다. 구체적인 위협 문구를 가정하지 않고 전달과 맥락을 나눠 보겠습니다.','h_q1')
    if v('h_q9') in ('4','5','6'):
        say(1,'judge','표현과 전달 경위를 알게 된 경로는 ‘'+case.states['h_q9']['display']+'’입니다. 직접 확인한 발언이나 자료의 내용으로 바꾸지 않겠습니다.','h_q9')
    if conflict:
        say(1,'judge','직접 전달받았다는 답변과 도달하지 않았다는 답변이 함께 있습니다. 같은 표현·상대방을 말하는지 확인하기 전에는 어느 쪽도 전제로 삼지 않겠습니다.','h_receipt','h_q9')
    else:
        receipt = v('h_receipt')
        if receipt == '1':
            say(1,'prosecutor','내용이 도달했고 그 뜻도 알았다는 응답입니다. 그러면 그 표현이 어떤 맥락에서 받아들여졌는지가 남습니다.','h_receipt')
            say(1,'defense','뜻을 알았다는 설명이 곧 협박을 인정했다는 뜻은 아닙니다. 내용의 성격부터 다퉈야 합니다.','h_receipt')
        elif receipt == '2':
            say(1,'prosecutor','도달은 했지만 뜻을 알았는지는 불분명하다는 응답입니다. 도달과 의미 인식을 나눠 확인해야겠군요.','h_receipt')
            say(1,'defense','읽거나 들었을 것이라고 추정해 그 빈틈을 메우지는 마십시오. 전송 기록과 인식 여부는 다릅니다.','h_receipt')
        elif receipt == '3':
            say(1,'prosecutor','상대방에게 도달하지 않았다는 응답입니다. 전달을 시도한 경위와 실제 도달은 구분해 살펴야 합니다.','h_receipt')
            say(1,'defense','그러면 상대방이 그 뜻을 알고 겁을 먹었다는 장면을 가정해서는 안 됩니다. 미수 여부도 별도 검토할 문제지요.','h_receipt')
        else:
            say(1,'judge','전달 여부는 확인되지 않았거나 설명이 다릅니다. 이미 전달된 위협이라는 전제는 두지 않겠습니다.','h_receipt')
    if '6' in methods:
        say(1,'prosecutor','다른 사람을 거쳐 전해졌다는 응답도 있습니다. 원래 표현과 중간 전달자의 설명을 구분해야 합니다.','h_q2','h_via')
        say(1,'defense','누가 전달을 부탁했는지와 실제로 어디까지 전해졌는지를 혼동하지 마십시오. 중간 사람의 말을 원래 발언처럼 만들 수도 없습니다.','h_q2','h_via')
    elif methods & {'3','4'}:
        say(1,'prosecutor','문자·서면이나 온라인을 통한 전달이라는 응답입니다. 보냈거나 게시했다는 것과 상대방이 인식했다는 것은 나눠 보겠습니다.','h_q2')
    elif '5' in methods:
        say(1,'prosecutor','행동·몸짓으로 전했다는 응답입니다. 말로 하지 않았더라도 어떤 뜻이 전해졌는지 확인해야 합니다.','h_q2')

    if specified and v('h_q6') in ('3','4'):
        exchange(2,(
            '표현이 막연하거나 농담·과장인지 다툰다는 응답입니다. 그래도 당시 상황에서는 실제 불이익으로 받아들일 수 있지 않았겠습니까?',
            '그 가능성만으로는 부족합니다. 앞뒤 대화와 관계를 보면 다른 뜻일 수도 있지요.',
            '그러니 표현 하나를 지우거나 강조하지 말고 당시 맥락과 함께 대조하자는 겁니다.',
            '좋습니다. 다만 지금 없는 구체적인 문구를 새로 만들어 위험성을 키워서는 안 됩니다.',
        ),'h_q6','h_q5')
    elif specified and v('h_q6') in ('1','2'):
        say(2,'prosecutor','대상과 방법 등이 언급됐다는 응답입니다. 그 구체성이 당시 상황에서 어떤 의미였는지 살펴야 합니다.','h_q6')
        say(2,'defense','구체적이었다는 선택만으로 위법한 위협이 입증되지는 않습니다. 정확한 내용과 경위를 대조해야지요.','h_q6')
    context = v('h_q5')
    if context == '2':
        say(2,'prosecutor','금전·계약 문제 중이었다는 응답입니다. 권리를 주장한 것인지, 그 범위를 넘어 압박한 것인지가 쟁점입니다.','h_q5')
        say(2,'defense','돈이나 계약에 관한 요구를 했다는 이유만으로 위협도, 정당한 권리행사도 단정할 수는 없습니다. 목적과 수단을 함께 보십시오.','h_q5')
    elif context == '5':
        say(2,'judge','신고·수사·재판과 관련된 대화라는 응답입니다. 그 배경만으로 보복 목적이 확인된 것은 아닙니다.','h_q5')
    if specified:
        topics.append('표현의 구체성과 전후 맥락')
    if not conflict and v('h_receipt') != '3':
        if v('h_q8') == '3':
            say(2,'defense','상대방이 대수롭지 않게 받아들였다는 응답입니다. 그 반응도 당시 상황의 일부로 봐야 하지 않습니까?','h_q8')
            say(2,'prosecutor','반응은 살펴야지요. 다만 실제로 겁을 먹었는지가 유일한 기준은 아닙니다. 내용과 상황이 일반적으로 공포심을 일으킬 정도인지도 봐야 합니다.','h_q8')
        elif v('h_q8') in ('1','2'):
            say(2,'prosecutor','위해를 걱정하거나 피했다는 응답도 있습니다. 어떤 내용과 경위에 대한 반응이었는지 살펴야 합니다.','h_q8')
            say(2,'defense','두렵거나 불쾌했다는 진술만으로 협박이 입증되지는 않습니다. 그 원인이 된 표현과 상황을 대조해야지요.','h_q8')

    if case.materials:
        say(2,'prosecutor','보유하거나 확인할 수 있다고 답한 자료는 '+' · '.join(m['label'] for m in case.materials)+'입니다. 실제 표현과 전후 상황 중 무엇을 담았는지 구분하겠습니다.','h_q7')
        say(2,'defense','자료가 있다는 답변을 곧바로 내용 확인으로 바꾸지는 마십시오. 서로 다른 자료의 발언과 반응을 붙여 하나의 장면으로 만들 수도 없습니다.','h_q7')
    else:
        say(2,'judge',{'none':'자료가 없다고 답했습니다. 다른 곳에도 증거가 없다는 뜻으로 넓히지는 않겠습니다.','unknown':'자료 보유 여부를 모른다는 응답입니다. 자료가 없다고 처리하지 않겠습니다.','unanswered':'자료 응답은 미입력입니다. 특정 자료가 있다는 전제는 두지 않겠습니다.'}[case.states['h_q7']['state']],'h_q7')
    contents = set(v('h_material_content') or [])
    if v('h_material_source') == '1' and contents and not contents & {'4','5','6'}:
        say(2,'prosecutor','원문을 확인했다고 답한 자료 한 건에 ‘'+case.states['h_material_content']['display']+'’이 있다는 설명입니다. 같은 자료 안에서 그 연결을 살펴보겠습니다.','h_material_source','h_material_content')
        say(2,'defense','그것도 사용자가 전한 내용입니다. 원문에 없는 말투나 행동을 보태 표현의 뜻을 단정해서는 안 됩니다.','h_material_content')
        topics.append('자료 한 건의 내용과 확인 경로')
    if v('h_procedure') in ('1','2','3','6'):
        say(3,'defense','처벌 의사와 관련한 응답도 있습니다. 합의했다는 말과 처벌을 원하지 않는다는 명시적인 뜻은 구분해야지요.','h_procedure')
        say(3,'prosecutor','누가 어떤 내용을 언제 표시했는지 확인해야 합니다. 일반 협박과 다른 규정이 적용되는 경우도 나눠 봐야 하고요.','h_procedure','h_proc_when','h_proc_source')
        topics.append('처벌불원 의사표시의 범위와 시점')
    links = precedent_links(case); result['precedents'] = links
    for key in ('225851','182937','2010do1017'):
        if key in links:
            for speaker,text in PRECEDENT_LINES[key]:
                say(3,speaker,text,precedent_id=key)
            result['cited'].append(key)
            break
    if set(v('h_special') or []) & {'1','2','3','4','5'} or v('h_family') in ('1','2'):
        say(4,'judge','물건·여러 사람·요구나 보복 관련 사정, 구체적인 가족 관계는 적용 규정을 달리할 수 있습니다. 선택지만으로 별도 죄명이나 절차 결과를 확정하지 않겠습니다.','h_special','h_family')
    result['summary'] = ['공방에서 살핀 쟁점: '+', '.join(topics)+'.', '실제 발언을 창작하거나 사용자 사건의 유무죄·처벌을 판단하지 않았습니다.', '진술·자료 보유와 법원이 인정한 사실은 구분했습니다.']
    say(4,'judge','오늘 살핀 핵심은 '+', '.join(topics[:2])+'입니다. 표현의 내용과 실제 전달, 당시 상황을 구분해 확인해야겠습니다.')
    say(5,'judge','이상으로 공방을 마치겠습니다. 결과지에서 실제 판례가 어떤 이유로 판단했는지 확인하고, 이 사건과 무엇이 다른지 살펴보십시오.')
    return result
