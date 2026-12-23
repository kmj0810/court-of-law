"""Choice-only intimidation form; versioned keys preserve historical meanings."""
from copy import deepcopy
from questionnaire import Field, is_active
from assault_questionnaire import choice

VERSION_KEY = '__intimidation_version'
HISTORY_KEY = '__intimidation_legacy'
RAW_HISTORY_KEY = '__intimidation_legacy_raw'
HEADINGS = ('표현과 전달 방식을 알려 주세요', '전달 여부와 당시 맥락을 알려 주세요', '자료와 처벌 의사를 구분해 주세요')


def is_new(answers):
    return answers.get(VERSION_KEY, {}).get('value') == '2'


def flatten(pages):
    return {key:value for n in ('1','2','3') for key,value in pages.get(n,{}).items()}


def groups_for(page, answers, *, include_conditional=False):
    c = choice
    if page == 1:
        fields = [
            c('h_role','R · 이번 협박 관련 사건에서 어떤 입장이신가요?',('전달받은 사람','말하거나 행동한 사람','양쪽에 관여한 사람','목격자','그 밖의 입장','모름'),unknown=('6',)),
            c('h_q1','Q1 · 어떤 종류의 말이나 행동을 문제 삼나요? (복수 선택)',('몸이나 생명을 해치겠다는 내용','재산·물건을 해치겠다는 내용','가족·지인·단체 등에 해를 주겠다는 내용','평판·직장 등 다른 불이익을 주겠다는 내용','구체적인 위해 내용 없는 거친 표현','선택지에 해당하는 내용 없음','그런 표현이나 행동이 없었다고 봄','모름'),multiple=True,exclusive=('6','7','8'),unknown=('8',)),
            c('h_q2','Q2 · 어떤 방식으로 전해졌다고 알고 있나요? (복수 선택)',('직접 대면해 말함','전화 통화','문자·메신저·서면','온라인 게시','행동·몸짓','다른 사람을 거침','그 밖의 방식','모름'),multiple=True,exclusive=('7','8'),unknown=('8',)),
            c('h_via','문제 된 말이나 행동이 다른 사람을 통해 어떻게 전달됐다고 알고 있나요?',('말한 사람이 전달을 부탁했다고 알고 있음','제3자가 들은 내용을 알렸다고 알고 있음','경위를 확인하지 못함','설명이 서로 다름','모름'),condition=(('h_q2','6'),),optional=True,unknown=('5',)),
            c('h_q3','Q3 · 말하거나 행동한 사람과 전달받은 사람의 관계는 무엇인가요?',('가족·친척','친구·지인','직장·학교 관계','온라인 관계','모르는 사람','그 밖의 관계','모름'),unknown=('7',)),
            c('h_family','전달받은 사람은 말하거나 행동한 사람의 부모·조부모 등인가요?',('본인의 부모·조부모 등','배우자의 부모·조부모 등','그 밖의 가족 관계','모름'),condition=(('h_q3','1'),),optional=True,unknown=('4',)),
        ]
    elif page == 2:
        fields = [
            c('h_q4','Q4 · 이번 사건에서 문제 된 말이나 행동은 몇 차례 있었나요?',('1회','2~3회','4회 이상','여러 날 반복','기억나지 않음','모름'),unknown=('5','6')),
            c('h_q5','Q5 · 어떤 상황에서 나온 표현이나 행동인가요?',('말다툼 중','금전·계약 문제 중','관계 갈등 중','특별한 갈등 없이','신고·수사·재판과 관련된 대화 중','선택지에 해당하는 상황 없음','모름'),unknown=('7',)),
            c('h_q6','Q6 · 문제 된 말이나 행동의 내용에 관해 다음 중 무엇을 알고 있나요?',('대상·방법·시점까지 언급','대상과 방법을 언급','막연한 불이익 표현','농담·과장인지 설명이 서로 다름','모름','내용을 확인하지 못함'),unknown=('5',)),
            c('h_receipt','문제 된 말이나 행동이 전달받을 사람에게 도달했으며, 그 의미도 이해됐다고 알고 있나요?',('도달했고 그 뜻도 알았다고 알고 있음','도달했지만 뜻을 알았는지는 불분명함','도달하지 않았다고 알고 있음','전달 여부를 확인하지 못함','모름','설명이 서로 다름'),unknown=('5',)),
            Field('h_date','발생 날짜 (알 때만 입력)',input_type='date',limit=10,required=False,optional=True,allow_other=False),
        ]
    else:
        procedure_sources = ['기록 원문에서 확인','당사자에게 직접 들음','다른 사람에게 전해 들음','확인하지 못함','모름']
        source_ids = ['2','3','4','5','6']
        if answers.get('h_role',{}).get('value') == '1':
            procedure_sources.insert(0,'전달받은 당사자인 내가 직접 표시함'); source_ids.insert(0,'1')
        fields = [
            c('h_q7','Q7 · 가지고 있거나 확인할 수 있는 자료는 무엇인가요? (복수 선택)',('메시지·채팅·서면','통화 녹음','CCTV·영상','목격자 정보','그 밖의 자료','자료 없음','보유 여부 모름'),multiple=True,exclusive=('6','7'),unknown=('7',)),
            c('h_q8','Q8 · 전달받은 사람은 어떤 반응을 보였다고 알고 있나요?',('실제 위해를 걱정함','피하거나 도움을 요청함','대수롭지 않게 받아들임','반응을 확인하지 못함','모름'),unknown=('5',)),
            c('h_q9','Q9 · 문제 된 말이나 행동과 전달 과정은 어떻게 알게 되었나요?',('내가 직접 듣거나 전달받음','자료 원문을 확인','당사자에게 직접 들음','다른 사람에게 전해 들음','정황을 보고 추측함','모름'),unknown=('6',)),
            c('h_material_source','주로 살펴볼 자료 한 건의 내용을 어떻게 알게 되었나요?',('원문을 직접 확인','다른 사람에게 전해 들음','내용은 확인하지 못함','모름'),condition=(('h_q7','1','2','3','4','5'),),optional=True,unknown=('4',)),
            c('h_material_content','그 자료 한 건에는 어떤 내용이 있나요? (복수 선택)',('문제 삼는 말이나 행동 자체','앞뒤 대화·당시 상황','전달받은 사람의 반응','다른 사람이 요약한 설명만 있음','선택지에 해당하는 내용 없음','내용을 판단하기 어려움'),multiple=True,exclusive=('4','5','6'),condition=(('h_q7','1','2','3','4','5'),('h_material_source','1')),optional=True),
            c('h_procedure','전달받은 사람이 처벌을 원하지 않는다고 명확히 밝힌 적이 있나요?',('수사기관이나 법원에 전달했다고 알고 있음','당사자에게만 말했다고 알고 있음','합의했지만 처벌 의사 표현은 모름','그런 표현을 한 적 없다고 알고 있음','모름','설명이 서로 다름'),optional=True,unknown=('3','5')),
            c('h_proc_when','수사기관·법원에 그 뜻을 전한 시점은 언제인가요?',('1심 판결 선고 전','1심 판결 선고 후','모름'),condition=(('h_procedure','1'),),optional=True,unknown=('3',)),
            c('h_proc_source','그 의사표시를 어떻게 확인했나요?',procedure_sources,ids=source_ids,condition=(('h_procedure','1'),),optional=True,unknown=('6',)),
            c('h_special','다음 사정이 있었나요? (복수 선택)',('여러 사람이 함께 위세를 보임','다칠 수 있는 물건을 휴대하거나 사용함','돈을 주거나 어떤 일을 하라는 요구가 함께 있었음','신고·수사·재판에 대한 보복이라는 설명이 있음','성적 촬영물 등을 이용한 위협이라는 설명이 있음','해당 없음','모름'),multiple=True,exclusive=('6','7'),optional=True,unknown=('7',)),
        ]
    return [[f] for f in fields if include_conditional or is_active(f,answers)]


def merge_page(pages,page,current,raw_history=None):
    result = deepcopy(pages)
    first = result.setdefault('1',{})
    if not is_new(first) and pages:
        first[HISTORY_KEY] = {'value':deepcopy(pages)}
        if raw_history is not None:
            first[RAW_HISTORY_KEY] = {'value':raw_history}
    first[VERSION_KEY] = {'value':'2'}
    target = result.setdefault(str(page),{})
    for (field,) in groups_for(page,flatten(result),include_conditional=True):
        target.pop(field.key,None)
    target.update(deepcopy(current))
    for _ in range(3):
        answers = flatten(result)
        for n in range(1,4):
            for (field,) in groups_for(n,answers,include_conditional=True):
                value = answers.get(field.key,{}).get('value')
                values = value if isinstance(value,list) else [value]
                invalid = field.options and value is not None and any(v not in field.choice_ids for v in values)
                if not is_active(field,answers) or invalid:
                    result.get(str(n),{}).pop(field.key,None)
    return result


def legacy_pages(pages):
    return pages.get('1',{}).get(HISTORY_KEY,{}).get('value',{}) if is_new(pages.get('1',{})) else pages


UNCONFIRMED = {'h_via':('3',),'h_q6':('6',),'h_receipt':('4',),'h_q8':('4',),
               'h_material_source':('3',),'h_material_content':('6',),'h_proc_source':('5',)}


def states_for(pages):
    answers = flatten(pages); states = {}
    for n in range(1,4):
        for (field,) in groups_for(n,answers,include_conditional=True):
            value = answers.get(field.key,{}).get('value')
            values = value if isinstance(value,list) else [value]
            if not is_active(field,answers):
                state,display = 'uncollected','현재 조건에서 수집하지 않음'
            elif value in (None,'',[]):
                state,display = 'unanswered','미입력'
            else:
                display = ' / '.join(dict(field.choice_items)[v] for v in values) if field.options else value
                state = 'answered'
                if any(v in field.unknown_choices for v in values):
                    state = 'unknown'
                elif any(v in UNCONFIRMED.get(field.key,()) for v in values):
                    state = 'unconfirmed'
                elif field.key == 'h_q7' and value == ['6']:
                    state = 'none'
            states[field.key] = dict(label=field.label,state=state,display=display)
    return states


def build_report(pages):
    from case_answers import load_active_pages
    active = load_active_pages('intimidation',pages)
    states = states_for(active); answers = flatten(active)
    show = lambda key: states[key]['display']
    labels = dict(next(g[0] for g in groups_for(3,answers) if g[0].key=='h_q7').choice_items)
    evidence = [(int(v)-1,labels[v],None) for v in answers.get('h_q7',{}).get('value',[]) if v not in ('6','7')]
    message = {'none':'자료가 없다고 답했습니다. 다른 곳에도 증거가 없다는 뜻은 아닙니다.',
               'unknown':'자료 보유 여부를 모른다고 답했습니다.','unanswered':'자료 응답은 미입력입니다.'}.get(states['h_q7']['state'])
    return dict(intimidation_version=2,title='사용자가 작성한 협박 관련 사건 기록',
                description='사용자 진술을 정리한 기록입니다. 표현의 실제 내용·전달·자료를 검증하거나 협박 성립을 판단한 결과가 아닙니다.',
                cards=[('작성자 입장',show('h_role'),'people'),('문제 삼는 내용',show('h_q1'),'warning'),('전달 방식',show('h_q2'),'chat'),('전달 여부',show('h_receipt'),'file')],
                timeline=[('당시 상황',show('h_q5')),('표현의 구체성',show('h_q6')),('상대방 반응',show('h_q8'))],
                evidence=evidence,evidence_message=message,
                review={'모르거나 확인하지 못한 항목':[s['label'] for s in states.values() if s['state'] in ('unknown','unconfirmed')]},
                sections=[[(g[0].label,show(g[0].key)) for g in groups_for(n,answers)] for n in range(1,4)],answer_states=states)
