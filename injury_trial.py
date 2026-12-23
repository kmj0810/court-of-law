"""Prewritten exchanges; user reports and medical contents remain unverified."""
from case_answers import load_case_answers
from injury_questionnaire import is_new

SPEAKERS = {'judge':'판사','prosecutor':'검사','defense':'변호인'}
STAGES = ('개정 안내','행동·부상 공방','원인·자료 공방','상황 검토','쟁점 정리','재판 종료')


def precedent_links(case):
    v = case.value
    acts = set(v('i_q2') or [])
    injuries = set(v('i_q1') or [])
    if v('i_q9') not in ('1','2','3'):
        return {}
    if not acts or acts & {'5','6','7'} or not injuries or injuries & {'5','6','7'}:
        return {}
    # References to proof issues only. No inference of medical truth or similar punishment.
    contents = set(v('i_record_content') or [])
    reviewed = '1' in (v('i_q7') or []) and v('i_record_source') == '1'
    links = {}
    if reviewed and v('i_q8') in ('3','4') and contents & {'2','4'}:
        links['187945'] = '진단 내용과 인과관계의 증명에 관한 법리 참고'
    if reviewed and '2' in (v('i_q7') or []) and v('i_q8') == '4':
        links['171405'] = '상해와 폭행의 입증을 구분하는 법리 참고'
    # The police-arrest facts needed for 2013고정1046 are not collected: never auto-cite it.
    return links


PRECEDENT_LINES = {
    '187945': (
        ('defense','대법원 2016도15018도 진단서가 있다는 데서 멈추지 않았습니다. 발급 경위와 실제 치료, 다른 원인 가능성을 다시 살피라며 원심을 파기환송했지요.'),
        ('prosecutor','진단서를 배척하라는 판결은 아닙니다. 진술과 진료 내용을 함께 대조하라는 것이지요. 다시 재판하도록 돌려보낸 결과를 무죄 확정으로 읽어서도 안 됩니다.'),
    ),
    '171405': (
        ('defense','서울북부지법 2012노1555에서는 진단서와 사진만으로 그 상처가 문제된 행동 때문에 생겼다는 점을 인정하지 않았습니다.'),
        ('prosecutor','다만 폭행 자체는 인정해 벌금 20만 원을 선고했지요. 상해 입증이 부족하다는 것과 행동 자체가 없다는 것은 다릅니다.'),
    ),
}


def build_injury_trial(pages):
    result = dict(supported=True,reason='',lines=[],summary=[],stages=STAGES,precedents={},cited=[])
    def say(stage, speaker, text, *inputs, precedent_id=None):
        line = dict(stage=stage,speaker=speaker,name=SPEAKERS[speaker],text=text,inputs=list(inputs))
        if precedent_id:
            line['precedent_id'] = precedent_id
        result['lines'].append(line)
    def exchange(stage, texts, *inputs):
        for speaker, text in zip(('prosecutor','defense','prosecutor','defense'), texts):
            say(stage,speaker,text,*inputs)

    if not is_new(pages.get('1',{})):
        result['legacy'] = True
        say(0,'judge','이전 상해 설문 기록으로 진행하는 가상재판입니다. 확인되지 않은 설명을 보태지 않고 공통 쟁점을 살펴보겠습니다. 실제 판결은 아닙니다.')
        exchange(1,(
            '행동과 부상, 둘 사이의 관련성을 나눠 보겠습니다. 진료를 받았다는 사실만으로 충분합니까?',
            '아닙니다. 어떤 상태였고 왜 생겼는지를 함께 확인해야 합니다.',
            '그렇다고 진단서가 없다는 이유만으로 부상이 없었다고 할 수도 없지요.',
            '맞습니다. 자료의 유무와 부상의 존재를 바꿔 말하지 말고 실제 기록을 살펴야 합니다.',
        ))
        result['summary'] = ['과거 기록에 새 선택지의 의미를 적용하지 않고 부상과 원인을 구분했습니다.']
        say(5,'judge','이상으로 공방을 마치겠습니다. 결과지에서 실제 판례가 부상과 원인을 어떻게 판단했는지 확인해 보십시오.')
        return result

    case = load_case_answers('injury',pages); v = case.value
    topics = ['부상·증상과 행동의 구분']
    say(0,'judge','입력한 진술을 바탕으로 상해 사건의 쟁점을 살펴보겠습니다. 실제 재판이나 판결은 아닙니다.')
    injuries = set(v('i_q1') or []); acts = set(v('i_q2') or [])
    concrete = bool(acts) and not acts & {'5','6','7'}
    described = bool(injuries) and not injuries & {'5','6','7'}
    if concrete:
        say(1,'prosecutor','문제 삼는 행동은 '+case.states['i_q2']['display']+'입니다. 그 뒤 어떤 부상이 생겼다는 것인지 구분해 보겠습니다.','i_q2')
        say(1,'defense','행동에 관한 진술과 그 행동이 부상을 일으켰다는 주장은 별개입니다. 그 연결부터 확인하시죠.','i_q2','i_q8')
    else:
        say(1,'judge','관련 행동이 없거나 특정되지 않았다는 응답입니다. 특정한 공격이 있었다고 전제하지 않고 부상과 원인을 나눠 보겠습니다.','i_q2')
    if described:
        say(1,'prosecutor','부상·증상에 관한 진술은 '+case.states['i_q1']['display']+'입니다. 치료와 생활 영향을 함께 살펴야 합니다.','i_q1')
        say(1,'defense','그 명칭을 고르는 것만으로 법률상 상해가 확인된 것은 아닙니다. 실제 상태가 무엇이었는지 봐야지요.','i_q1')
    elif injuries == {'5'}:
        say(1,'judge','부상이나 증상이 없다고 알고 있다는 응답입니다. 숨은 부상을 가정하지 않고, 어떤 행동이 있었다는 설명인지와 구분하겠습니다.','i_q1')
    else:
        say(1,'judge','부상 여부는 확인되지 않았습니다. 다쳤다는 전제도, 다치지 않았다는 전제도 두지 않겠습니다.','i_q1')

    treatment = v('i_q4'); impact = v('i_q5')
    if treatment == '1':
        say(2,'defense','진료받지 않았다는 응답입니다. 진단서가 없다는 것과 부상이 없다는 것은 같은 말이 아니지요.','i_q4')
        say(2,'prosecutor','그 점은 같습니다. 증상과 생활의 변화가 무엇으로 뒷받침되는지를 봐야겠군요.','i_q4','i_q5')
    elif treatment in ('2','3','4','5'):
        say(2,'prosecutor','진료·치료에 관한 설명은 ‘'+case.states['i_q4']['display']+'’입니다. 당시 상태를 보여줄 기록을 확인할 필요가 있습니다.','i_q4')
        say(2,'defense','치료를 받았다는 답변이 원인까지 설명하지는 않습니다. 언제 어떤 증상을 보고 치료했는지가 남아 있습니다.','i_q4','i_q8')
    if impact in ('1','2'):
        say(2,'defense','생활 영향은 '+case.states['i_q5']['display']+'이라는 응답입니다. 증상 이름만으로 그 정도를 키워 말하지 마십시오.','i_q5')
        say(2,'prosecutor','반대로 일상생활이 가능했다는 사정 하나로 상해를 지울 수도 없습니다. 실제 상태와 경과를 함께 봐야 합니다.','i_q5')
    elif impact in ('3','4'):
        say(2,'prosecutor','생활에 지장이 있었다는 설명도 있습니다. 어떤 기능에 어떤 변화가 생겼는지가 중요합니다.','i_q5')
        say(2,'defense','지장이나 제한이 있다는 응답을 곧바로 중상해로 넓히지는 마십시오. 그 정도는 따로 확인해야 합니다.','i_q5')
    topics.append('치료와 일상생활 영향')

    timing = v('i_q8')
    source = v('i_q9')
    if source in ('4','5','6'):
        say(2,'judge','부상과 원인 설명의 주된 출처는 '+case.states['i_q9']['display']+'이라는 응답입니다. 당사자의 직접 진술이나 진료기록의 판단으로 바꾸지 않겠습니다.','i_q9')
    if concrete and described:
        if timing == '1':
            exchange(2,(
                '행동 직후 증상을 확인했다는 응답입니다. 시간상 연결은 원인을 살필 단서가 되지 않습니까?',
                '단서는 되지요. 하지만 직후라는 말만으로 다른 원인이 배제되는 것은 아닙니다.',
                '그러면 증상 부위와 행동 내용, 당시 기록이 맞물리는지를 봐야겠군요.',
                '그 대조가 필요하다는 데 동의합니다. 아직 그 내용까지 확인한 것으로 말하지 마십시오.',
            ),'i_q8','i_q9')
        elif timing == '2':
            exchange(2,(
                '증상을 나중에 확인했다는 응답입니다. 그 사이의 경과를 확인해야 합니다.',
                '늦게 확인했다는 이유만으로 이번 행동과 무관하다고 볼 수는 없지요.',
                '무관하다는 단정이 아닙니다. 처음 증상을 알게 된 때와 진료 경위를 대조하자는 겁니다.',
                '그렇다면 기록에 없는 시간 간격이나 다른 사고를 새로 끼워 넣어서는 안 됩니다.',
            ),'i_q8')
        elif timing in ('3','4'):
            exchange(2,(
                '원인 설명에 다른 가능성이나 다툼이 있다는 응답입니다. 무엇이 이번 행동과 부상을 연결합니까?',
                '그 연결이 바로 쟁점입니다. 부상 기록이 있다는 말로 원인에 관한 다툼까지 끝낼 수는 없지요.',
                '그렇다고 다른 원인의 가능성만 말하고 끝낼 수도 없습니다. 각 설명이 실제 자료와 맞는지 봐야 합니다.',
                '동의합니다. 가능성이 곧 다른 원인이 확인됐다는 뜻은 아니니, 어느 쪽도 결론을 앞당기지 마십시오.',
            ),'i_q8')
        topics.append('행동과 부상의 관련성')

    if case.materials:
        say(2,'prosecutor','보유하거나 확인할 수 있다고 답한 자료는 '+' · '.join(m['label'] for m in case.materials)+'입니다. 각각 무엇을 담았는지 구분하겠습니다.','i_q7')
        say(2,'defense','자료의 존재와 내용은 다릅니다. 각 자료가 보여주는 상태와 경위를 실제로 대조해야 합니다.','i_q7')
    else:
        say(2,'judge',{'none':'자료가 없다고 답했습니다. 그 답변을 부상이 없다는 뜻으로 바꾸지는 않겠습니다.', 'unknown':'자료 보유 여부는 모른다는 응답입니다. 자료 없음과 구분하겠습니다.', 'unanswered':'자료 응답은 미입력입니다. 특정 자료를 근거로 삼지는 않겠습니다.'}[case.states['i_q7']['state']],'i_q7')
    contents = set(v('i_record_content') or [])
    if v('i_record_source') == '1' and contents and not contents & {'5','6'}:
        say(2,'prosecutor','진료 자료 한 건에는 ‘'+case.states['i_record_content']['display']+'’라는 내용이 있다는 설명입니다. 그 기재가 무엇을 뜻하는지 살펴보지요.','i_record_source','i_record_content')
        say(2,'defense','그것도 사용자가 전한 기재입니다. 의사의 관찰과 환자가 말한 경위, 원인에 관한 판단을 섞어서는 안 됩니다.','i_record_content')
        topics.append('진료 자료 기재의 의미')
    links = precedent_links(case); result['precedents'] = links
    for key in ('171405','187945'):
        if key in links:
            for speaker,text in PRECEDENT_LINES[key]:
                say(2,speaker,text,precedent_id=key)
            result['cited'].append(key)
            break
    situation = v('i_q6')
    if concrete and situation in ('3','4'):
        say(3,'prosecutor', '서로 몸싸움 중이었다는 응답입니다. 각 행동의 순서와 정도를 나눠 봐야 하지 않습니까?' if situation=='3' else '방어·회피 과정이라는 응답입니다. 그 목적에 필요한 범위의 행동이었는지가 남아 있습니다.','i_q6')
        say(3,'defense','상대의 행동을 빼고 결과만 봐서도 안 됩니다. 그 경위가 확인돼야 공격인지 방어인지 논할 수 있지요.','i_q6')
        topics.append('행위 당시 상황')
    if v('i_explain_source') in ('1','2','3','7') and v('i_reason') and not set(v('i_reason')) & {'6','7','8'}:
        origin = {'1':'당사자에게 직접 들었다는 설명','2':'설명 자료에서 봤다는 내용','3':'다른 사람에게 전해 들었다는 설명','7':'행위를 한 작성자의 설명'}[v('i_explain_source')]
        say(3,'judge',origin+'은 '+case.states['i_reason']['display']+'입니다. 실제 경위와 맞는지는 따로 살피겠습니다.','i_explain_source','i_reason')
        say(3,'prosecutor','그 목적을 말했다는 것과 실제로 필요한 행동이었다는 것은 다릅니다. 수단과 정도도 확인해야지요.','i_reason')
        say(3,'defense','그렇다고 목적을 배제해서도 안 됩니다. 설명을 반박하려면 실제 행동과 맞지 않는 지점을 살펴야 합니다.','i_reason')
    if v('i_family') in ('1','2') or set(v('i_special') or []) & {'1','2'}:
        say(4,'judge','가족의 구체적인 관계나 물건·여러 사람 관련 사정은 적용 규정을 달리할 수 있습니다. 선택지만으로 별도 죄명을 확정하지 않겠습니다.','i_family','i_special')
    result['summary'] = ['공방에서 살핀 쟁점: '+', '.join(topics)+'.', '진단서의 유무만으로 상해와 원인을 판단하지 않았습니다.', '사용자 진술과 실제 판례의 인정 사실을 구분했습니다.']
    say(4,'judge','오늘의 핵심은 '+', '.join(topics[:3])+'입니다. 부상의 상태와 그 원인을 각각 확인한 뒤 함께 살펴야겠습니다.')
    say(5,'judge','이상으로 공방을 마치겠습니다. 결과지에서 실제 판례의 판단 이유와 결과를 확인하고, 이 사건과 무엇이 다른지 살펴보십시오.')
    return result
