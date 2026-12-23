"""Prewritten assault exchanges using active, reported questionnaire answers only."""
from case_answers import load_case_answers
from assault_questionnaire import is_new

SPEAKERS = {'judge':'판사','prosecutor':'검사','defense':'변호인'}
STAGES = ('개정 안내','행동·상황 공방','결과·설명 공방','자료 검토','쟁점 정리','재판 종료')


def precedent_links(case):
    v = case.value
    acts = set(v('a_q1') or [])
    links = {}
    # These are issue references, never similarity/penalty matches.
    if v('a_q6') in ('2','3') and '4' in (v('a_q7') or []) and not acts & {'5','6','7'}:
        links['171405'] = '폭행과 상해 입증을 구분하는 법리 참고'
    if (v('a_q2')=='1' and '1' in acts and v('a_source') in ('1','2','7')
            and v('a_reason')==['4']):
        links['209335'] = '행위의 목적·경위를 종합해 살핀 법리 참고'
    if (v('a_procedure')=='1' and v('a_proc_when')=='1'
            and (v('a_proc_source')=='2' or (v('a_role')=='1' and v('a_proc_source')=='1'))
            and v('a_special')==['3'] and v('a_q6')=='1' and not acts & {'4','5','6','7'}):
        links['231289'] = '기소 전 처벌불원 의사표시의 효력에 관한 절차 참고'
    return links


PRECEDENT_LINES = {
 '171405':(
  ('defense','진료 기록이 있다는 것과 그 부상이 이번 행동 때문에 생겼다는 것은 다릅니다. 서울북부지법 2012노1555도 그 연결을 따로 살폈습니다.'),
  ('prosecutor','그 사건은 상해 입증은 부족하다고 보았지만, 폭행행위는 인정해 벌금 20만 원을 선고했습니다. 부상의 원인과 행동 자체의 입증은 나눠야지요.'),
 ),
 '209335':(
  ('defense','울산지법 2018노1296은 팔 등을 잡은 행동의 목적과 당시 경위를 함께 살펴 무죄 판단을 유지했습니다. 행동의 이름만으로 판단하지 않았지요.'),
  ('prosecutor','가족이거나 말렸다는 이유만으로 허용한 판결은 아닙니다. 그 사건에서 인정한 구체적인 경위가 여기에서도 뒷받침되는지 봐야 합니다.'),
 ),
 '231289':(
  ('defense','청주지법 87고단835는 기소 전에 명시한 처벌불원 의사를 나중에 바꿨더라도 철회의 효력이 없다고 보아 공소를 기각했습니다.'),
  ('prosecutor','그때는 명시적인 의사표시와 시점이 인정됐습니다. 여기서도 합의 여부와 구분해 그 내용·주체·시점을 확인해야 합니다. 공소기각이 폭행 사실이 없다는 판단은 아닙니다.'),
 ),
}


def build_assault_trial(pages):
    result = dict(supported=True,reason='',lines=[],summary=[],stages=STAGES,precedents={},cited=[])
    def say(stage,speaker,text,*inputs,precedent_id=None):
        line=dict(stage=stage,speaker=speaker,name=SPEAKERS[speaker],text=text,inputs=list(inputs))
        if precedent_id:line['precedent_id']=precedent_id
        result['lines'].append(line)
    def exchange(stage,texts,*inputs):
        for speaker,text in zip(('prosecutor','defense','prosecutor','defense'),texts):say(stage,speaker,text,*inputs)
    if not is_new(pages.get('1',{})):
        result['legacy']=True
        say(0,'judge','이전 폭행 설문 기록으로 진행하는 가상재판입니다. 새 질문에 없는 설명을 덧붙이지 않고 공통 쟁점만 살펴보겠습니다. 실제 판결은 아닙니다.')
        exchange(1,(
            '사람을 향한 행동이 있었는지부터 살펴야 합니다. 어떤 행동을 근거로 판단할 것입니까?',
            '그 행동과 당시 상황을 나눠 확인해야 합니다. 다툼이 있었다는 말이 곧 폭행의 증명은 아닙니다.',
            '그렇다고 부상이 없다는 이유만으로 행동 자체를 지울 수도 없지요.',
            '부상 여부도 기록으로 확인할 일입니다. 없는 상황을 가정하지 말고 실제로 수집한 범위를 살펴야 합니다.',
        ))
        say(5,'judge','행동과 경위, 행동 후 상태를 나눠 확인해야 한다는 점을 정리하며 공방을 마치겠습니다. 결과지에서 실제 판례의 결과와 비교할 수 없는 부분을 확인해 보십시오.')
        result['summary']=['과거 Q1~Q9와 자유입력 원문은 보존했습니다. 새 문항의 설명·인정으로 바꾸지 않았습니다.','정보를 보충해 만들지 않는 공통 쟁점 공방입니다.']
        return result
    case=load_case_answers('assault',pages);v=case.value;acts=set(v('a_q1') or []);topics=[]
    say(0,'judge','입력한 진술을 바탕으로 폭행 사건의 쟁점을 살펴보겠습니다. 실제 재판이나 판결은 아닙니다.')
    if acts & {'5','6','7'} or not acts:
        say(1,'judge','구체적인 신체 행동이 특정되지 않았거나 없었다는 응답입니다. 때리거나 밀쳤다는 사실을 새로 만들지는 않겠습니다.','a_q1')
        say(1,'prosecutor','그렇다면 사람을 향한 어떤 행동이 문제인지부터 확인해야 합니다. 다툼의 존재와 행동 자체는 다른 문제입니다.','a_q1')
        say(1,'defense','맞습니다. 문제 행동이 밝혀지기 전에 부상이나 고의부터 거꾸로 맞춰서는 안 됩니다.','a_q1')
    else:
        label=case.states['a_q1']['display']
        say(1,'prosecutor',f'문제된 행동은 {label}이라는 진술입니다. 사람을 향해 어떤 힘을 가한 것인지 살펴야 합니다.','a_q1')
        if '4' in acts:
            contact=v('a_contact')
            if contact=='2':
                say(1,'defense','물건이 몸에 닿지 않았다는 응답입니다. 물건을 움직였다는 이유만으로 사람을 폭행했다고 할 수는 없습니다.','a_contact')
                say(1,'prosecutor','접촉이 없다는 이유만으로 검토가 끝나는 것도 아닙니다. 사람을 향한 행동이었는지, 거리와 위험은 어땠는지 따져야 합니다.','a_contact')
            elif contact=='1':
                say(1,'defense','닿았다는 응답도 경위와 고의를 함께 봐야 합니다. 우연한 접촉 가능성을 건너뛰어서는 안 됩니다.','a_contact')
            else:
                say(1,'defense','접촉 여부부터 불분명합니다. 몸에 맞았다는 장면을 전제로 주장하지는 마십시오.','a_contact')
        else:
            say(1,'defense','그 행동의 경위까지 확인해야 합니다. 같은 동작이라도 다툼에 나선 것인지 막는 과정인지가 다를 수 있습니다.','a_q1','a_q3')
    situation=v('a_q3')
    if acts & {'5','6','7'} or not acts:
        say(1,'judge','행동이 없거나 특정되지 않았다는 응답과 당시 상황의 설명을 구분해 확인하겠습니다.','a_q1','a_q3')
    elif situation=='2':
        exchange(1,(
            '서로 신체적 행동이 오갔다는 응답입니다. 상대가 행동했다는 이유만으로 이번 행동이 모두 정당해집니까?',
            '모두 정당하다는 주장이 아닙니다. 어떤 행동을 막으려 했는지와 그 순서를 함께 보자는 겁니다.',
            '그 순서와 필요한 범위가 핵심이겠군요. 서로 행동했다는 말만으로 어느 쪽 책임도 정할 수는 없습니다.',
            '각 행동을 나눠 보십시오. 먼저 행동한 사람이 누구라는 설명 하나로 그 뒤 모든 행동이 설명되지는 않습니다.',
        ),'a_q3','a_q8')
    elif situation=='3':
        exchange(1,(
            '상대의 행동을 막는 과정이라는 응답입니다. 어떤 행동을 막으려 했는지가 먼저 아닙니까?',
            '그렇지요. 하지만 막는 동작을 공격과 같은 뜻으로 다뤄서도 안 됩니다.',
            '막으려 했다는 설명만으로 필요한 범위였다고 볼 수도 없습니다. 당시 상황과 수단을 확인해야 합니다.',
            '그 범위를 확인하기 전에 정당화도, 과도한 공격이라는 결론도 앞당기지 마십시오.',
        ),'a_q3','a_q8')
    elif situation=='4':
        exchange(1,(
            '우발적인 접촉이라는 응답입니다. 의도한 행동인지, 우연히 닿은 것인지 경위를 확인해야 합니다.',
            '접촉이 있었다는 말로 공격할 의도까지 인정한 것은 아닙니다.',
            '그러니 동작의 방향과 상황을 보자는 겁니다. 결과만으로 정할 수는 없지요.',
            '그 방향도 수집하지 않은 내용이라면 사실처럼 채워 넣어서는 안 됩니다.',
        ),'a_q3')
    elif situation=='6':
        say(1,'judge','당시 상황에 관한 설명이 서로 다릅니다. 한쪽 설명을 이미 확인된 사실로 삼지 않고 행동과 경위를 나눠 보겠습니다.','a_q3')
    elif situation=='1':
        say(1,'defense','일방적이었다는 것도 지금은 작성자의 진술입니다. 행동 내용과 당시 상황을 근거로 검토해야 합니다.','a_q3')
    topics.append('행동과 당시 상황')
    reason=v('a_reason') or []
    if v('a_source') in ('1','2','3','7') and reason and not set(reason)&{'6','7','8'}:
        origin={'1':'당사자에게 직접 들었다는 설명','2':'자료 원문에서 봤다는 설명','3':'다른 사람에게 전해 들었다는 설명','7':'행위를 한 작성자 자신의 설명'}[v('a_source')]
        say(2,'judge',f'{origin}은 {case.states["a_reason"]["display"]}입니다. 그 설명과 실제 경위가 맞는지는 나눠 살피겠습니다.','a_source','a_reason')
        say(2,'prosecutor','설명한 목적만으로 모든 수단이 허용되지는 않습니다. 왜 그 행동이 필요했는지도 봐야 합니다.','a_reason')
        say(2,'defense','그렇다고 목적을 무시해서도 안 됩니다. 실제 행동의 정도와 당시 상황에 비춰 반박해야 합니다.','a_reason')
        topics.append('설명의 출처와 행동 목적')
    injury=v('a_q6')
    if injury=='1':
        say(2,'prosecutor','눈에 띄는 부상이 없다는 응답입니다. 그렇다고 신체에 대한 행동이 없었다는 뜻은 아닙니다.','a_q6')
        say(2,'defense','반대로 보이지 않는 부상이 있다고 새로 가정해서도 안 됩니다. 행동 자체와 결과를 구분하시죠.','a_q6')
    elif injury in ('2','3'):
        say(2,'prosecutor','통증·멍이나 진료에 관한 응답이 있습니다. 이번 행동과 어떤 관련이 있는지 확인해야 합니다.','a_q6')
        say(2,'defense','진료를 받았다는 말만으로 상해나 그 원인이 입증되지는 않습니다. 시점과 기록 내용을 따로 보셔야 합니다.','a_q6')
    else:
        say(2,'judge','부상 상태는 확인되지 않았습니다. 다쳤다거나 다치지 않았다는 전제 없이 행동을 살펴야겠습니다.','a_q6')
    topics.append('행동 후 상태와 관련성')
    if v('a_procedure') in ('1','2','3','6'):
        say(2,'defense','처벌 의사와 관련한 응답도 있습니다. 합의했다는 말과 명시적으로 처벌을 원하지 않는다는 표시는 구분해야 합니다.','a_procedure')
        say(2,'prosecutor','표현한 사람과 그 내용, 시점·사건 범위도 확인해야지요. 이 답변만으로 재판을 끝낼 수 있다고 단정해서는 안 됩니다.','a_procedure','a_proc_when','a_proc_source')
    links=precedent_links(case);result['precedents']=links
    for key in ('231289','171405','209335'):
        if key in links:
            for speaker,text in PRECEDENT_LINES[key]:say(2,speaker,text,precedent_id=key)
            result['cited'].append(key);break
    if case.materials:
        say(3,'prosecutor','보유하거나 확인할 수 있다고 답한 자료는 '+ ' · '.join(m['label'] for m in case.materials)+'입니다. 행동과 전후 상황 중 무엇을 담았는지 확인하겠습니다.','a_q7')
        say(3,'defense','자료가 있다는 답변을 내용의 확인으로 바꾸지는 마십시오. 영상과 진술이 서로 일치하는지도 실제로 대조해야 합니다.','a_q7')
    else:
        state=case.states['a_q7']['state']
        text={'none':'자료가 없다고 답했습니다. 다른 곳에도 증거가 없다는 뜻으로 넓히지는 않겠습니다.','unknown':'자료 보유 여부는 모른다는 응답입니다. 자료가 없다고 취급하지 않겠습니다.','unanswered':'자료에 관한 답변은 미입력입니다. 특정 자료가 있다는 전제는 두지 않겠습니다.'}[state]
        say(3,'judge',text,'a_q7')
    if set(v('a_special') or [])&{'1','2'}:
        say(4,'judge','여러 사람의 행동이나 물건 관련 사정이 선택돼 있습니다. 일반 폭행과 다른 규정의 검토가 필요한지 확인하되, 선택지만으로 죄명을 확정하지 않겠습니다.','a_special')
    if v('a_family') in ('1','2'):
        say(4,'judge','부모·조부모 등과의 관계라는 응답도 있습니다. 단순히 가족이라는 말과 구체적인 법률상 관계를 구분해 살펴야 합니다.','a_family')
    result['summary']=['공방에서 살핀 쟁점: '+', '.join(topics)+'.','사용자 진술과 법원이 인정한 판례의 사실은 구분했습니다.','유죄·무죄나 예상 처벌을 판단하지 않았습니다.']
    say(4,'judge','오늘 살핀 핵심은 '+', '.join(topics[:2])+'입니다. 행동 자체와 경위, 결과를 각각 확인한 뒤 함께 살펴야겠습니다.')
    say(5,'judge','이상으로 공방을 마치겠습니다. 결과지에서 실제 판례는 어떤 이유로 판단했는지 확인하고, 이 사건과 무엇이 다른지 살펴보십시오.')
    return result
