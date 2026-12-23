"""Prewritten disputes; user selections never become judicial findings."""
from case_answers import load_case_answers
from defamation_questionnaire import is_new
SPEAKERS={'judge':'판사','prosecutor':'검사','defense':'변호인'}
STAGES=('개정 안내','표현·대상','공개 범위','진실·공익','쟁점 정리','재판 종료')


def response_conflicts(case):
    return '1' in (case.value('d_q2') or []) and case.value('d_q4')=='1'


def precedent_links(case):
    v=case.value
    if response_conflicts(case):
        return {}
    if v('d_q1') not in ('1','2','3','5') or v('d_q3') not in ('1','2') or v('d_q9') not in ('1','2'):
        return {}
    contents=set(v('d_material_content') or [])
    if v('d_material_source')!='1' or not {'1','2'}<=contents:
        return {}
    if v('d_q4')=='1':
        return {}
    if (v('d_q4')=='2' and v('d_audience') in ('1','2') and v('d_spread')=='2'):
        return {'2015do12933':'특정 소수·비밀 유지 관계의 전파가능성에 관한 법리 참고'}
    if ('2' in (v('d_q2') or []) and v('d_q4')=='3' and '2' in (v('d_q8') or [])
            and v('d_purpose_source') in ('1','2','3') and '3' in contents and v('d_q6')=='1' and v('d_truth_source')=='1'):
        return {'2022do4171':'단체 채팅방·피해 예방 목적에 관한 법리 참고'}
    if '3' in (v('d_q2') or []) and v('d_q4')=='4':
        return {'2020do5813':'공개된 발언과 공연성에 관한 법리 참고'}
    return {}


PRECEDENT_LINES={
'2015do12933':(('defense','대법원 2015도12933은 친한 친구 한 명 앞에서 한 발언의 전파가능성을 충분히 심리하지 않은 원심을 파기환송했습니다.'),('prosecutor','친하다는 이유만으로 끝낼 수도 없지요. 그 관계에도 불구하고 퍼질 특별한 사정이 있었는지 구체적으로 살펴야 합니다.')),
'2022do4171':(('defense','대법원 2022도4171은 동창 채팅방에서 피해를 예방하려는 목적 등을 살펴, 비방 목적이 충분히 증명됐다고 본 원심을 파기환송했습니다.'),('prosecutor','주의를 당부했다는 설명만 받아들인 판결은 아닙니다. 그 사건에서 확인한 사실과 주된 동기를 이 사건에서도 따로 확인해야지요.')),
'2020do5813':(('prosecutor','대법원 2020도5813은 공개된 장소에서 다른 사람도 들을 정도로 한 발언의 공연성을 인정해 상고를 기각했습니다.'),('defense','그 판결도 소수에게 전해진 표현의 전파가능성은 엄격히 증명해야 한다고 했습니다. 장소와 관계를 빼고 인원수만 비교해서는 안 됩니다.'))}


def build_defamation_trial(pages):
    result=dict(supported=True,reason='',lines=[],summary=[],stages=STAGES,precedents={},cited=[])
    def say(stage,speaker,text,*inputs,precedent_id=None):
        line=dict(stage=stage,speaker=speaker,name=SPEAKERS[speaker],text=text,inputs=list(inputs))
        if precedent_id:line['precedent_id']=precedent_id
        result['lines'].append(line)
    say(0,'judge','입력한 진술을 바탕으로 표현과 전달 범위를 살펴보겠습니다. 실제 재판이나 사용자 사건의 판결은 아닙니다.')
    if not is_new(pages.get('1',{})):
        result['legacy']=True
        say(1,'prosecutor','표현이 구체적인 사실을 말한 것인지, 다른 사람이 누구에 관한 말인지 알 수 있었는지부터 나눠 보겠습니다.')
        say(1,'defense','과거 설문에 없는 표현이나 전달 경위는 덧붙이지 마십시오. 원래 기록과 지금 확인할 쟁점은 구분해야 합니다.')
        topics=['표현의 성격과 대상','공개 범위와 당시 맥락']
    else:
        case=load_case_answers('defamation',pages);v=case.value;topics=['표현의 성격과 대상','공개 범위와 당시 맥락']
        kind=v('d_q1')
        if kind in ('1','2','3','5'):
            say(1,'prosecutor','구체적인 사실에 관한 표현이라는 응답입니다. 그 내용이 다른 사람의 사회적 평가를 떨어뜨릴 수 있는지가 쟁점입니다.','d_q1')
            say(1,'defense','표현의 종류를 골랐을 뿐 실제 문구가 확인된 것은 아닙니다. 의견과 사실 주장이 섞여 있다면 각각 나눠야지요.','d_q1')
        elif kind=='4':
            say(1,'prosecutor','욕설·의견·평가 중심이라는 응답입니다. 구체적인 사실을 전했는지부터 구분하겠습니다.','d_q1')
            say(1,'defense','불쾌한 평가라는 이유만으로 사실을 적시한 명예훼손이 되지는 않습니다. 모욕 등 다른 쟁점도 섞지 마십시오.','d_q1')
        else:say(1,'judge','구체적 표현 내용은 전제하지 않겠습니다. 실제 문구와 앞뒤 맥락을 먼저 확인해야 합니다.','d_q1')
        if v('d_q3') in ('3','4','5'):
            say(1,'defense','누구를 가리켰는지도 다투어지거나 불분명합니다. 특정인을 지목한 말이었다고 먼저 정하면 안 됩니다.','d_q3')
        scope=v('d_q4')
        if response_conflicts(case):
            say(2,'judge','공개 온라인 게시와 대상 당사자에게만 전달됐다는 응답이 함께 있습니다. 같은 표현의 공개 설정과 실제 전달 범위를 다시 확인하기 전에는 어느 쪽도 확정하지 않겠습니다.','d_q2','d_q4')
        elif scope=='1':
            say(2,'prosecutor','대상 당사자에게만 전해졌다는 응답입니다. 제3자에게도 공개됐다는 장면을 가정하지 않겠습니다.','d_q4')
            say(2,'defense','그러면 다른 사람이 들었다는 전제로 공연성을 인정해서는 안 됩니다. 별도로 확인할 사정이 있는지부터 보십시오.','d_q4')
        elif scope=='2':
            say(2,'prosecutor','특정한 한두 사람에게 전했다는 응답입니다. 그 범위만으로 공연성 문제가 끝나지는 않습니다.','d_q4')
            say(2,'defense','반대로 누구든 퍼뜨릴 수 있다는 추측도 부족하지요. 관계와 장소, 대화 경위를 구체적으로 확인해야 합니다.','d_q4','d_audience','d_spread')
        elif scope in ('3','4'):
            say(2,'prosecutor','모임 구성원이나 불특정 다수에게 전해졌다는 응답입니다. 실제 접근 범위와 알아볼 수 있었던 대상을 대조하겠습니다.','d_q4')
            say(2,'defense','그 범위가 넓다는 것과 표현 내용·고의가 입증됐다는 것은 별개입니다. 게시 설정이나 대화 상황도 빠뜨리지 마십시오.','d_q4')
        else:say(2,'judge','전달 범위는 아직 확인되지 않았습니다. 특정 다수가 보았다는 전제를 두지 않겠습니다.','d_q4')
        if not response_conflicts(case) and set(v('d_q2') or []) & {'1','2','4'}:
            say(2,'prosecutor','온라인이나 통신을 통한 표현이라는 응답도 있습니다. 이용 방식과 적용 규정의 요건을 따로 살피겠습니다.','d_q2')
            say(2,'defense','온라인에 올렸다는 이유만으로 비방 목적까지 인정할 수는 없습니다. 표현의 성격과 주된 동기를 나눠야지요.','d_q2')
        truth=v('d_q6')
        if truth in ('1','2','3'):
            say(3,'prosecutor','내용이 사실에 맞는지에 관한 입장도 제출됐습니다. 그 입장을 뒷받침하는 원자료와 표현 당시의 인식을 구분해야 합니다.','d_q6','d_truth_source')
            say(3,'defense','사용자의 판단이 법원의 사실 인정은 아닙니다. 나중에 틀렸다고 확인된 것과 당시 거짓임을 알았다는 것도 같지 않습니다.','d_q6')
        purposes=set(v('d_q8') or [])
        if purposes & {'2','3'}:
            say(3,'defense','피해 예방이나 공적 문제 제기라는 설명도 있습니다. 누구의 어떤 이익을 위한 표현이었는지 살펴야 합니다.','d_q8','d_purpose_source')
            say(3,'prosecutor','그 명분만으로 공익성이 정해지지는 않습니다. 설명의 출처와 주된 동기, 공개 방식까지 함께 보겠습니다.','d_q8')
            topics.append('진실성과 공익 관련 사정')
        if case.materials:
            say(3,'prosecutor','확인할 수 있다고 답한 자료는 '+' · '.join(m['label'] for m in case.materials)+'입니다. 그 안의 실제 표현과 전달 대상을 구분하겠습니다.','d_q7')
            say(3,'defense','자료가 있다는 응답을 내용이나 진위의 검증으로 바꾸지 마십시오. 서로 다른 기록을 이어 새로운 발언을 만들 수도 없습니다.','d_q7')
        else:say(3,'judge','자료 응답은 ‘'+case.states['d_q7']['display']+'’입니다. 자료의 존재와 표현 내용의 증명은 구분하겠습니다.','d_q7')
        if v('d_procedure') in ('1','2'):
            say(3,'defense','합의와 처벌을 원하지 않는다는 의사표시는 구분해야 합니다. 적용 죄명과 표시 시점도 확인해야지요.','d_procedure')
        links=precedent_links(case);result['precedents']=links
        for key in links:
            for speaker,text in PRECEDENT_LINES[key]:say(3,speaker,text,precedent_id=key)
            result['cited'].append(key)
            break
    result['summary']=['공방에서 살핀 쟁점: '+', '.join(topics),'사용자 진술과 법원이 인정한 사실, 실제 판례의 결과는 구분됩니다.']
    say(4,'judge','표현의 성격, 알아볼 수 있었던 대상과 공개 범위가 핵심입니다. 진실 여부와 당시 목적도 출처와 맥락을 구분해 확인해야겠습니다.')
    say(5,'judge','이상으로 공방을 마치겠습니다. 다음 결과지에서 실제 법원이 어떤 이유로 판단했는지, 이 사건과 무엇이 다른지 확인하십시오.')
    return result
