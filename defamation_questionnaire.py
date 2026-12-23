"""Choice-only defamation form; versioned keys preserve historical meanings."""
from copy import deepcopy
from questionnaire import Field, is_active
from assault_questionnaire import choice

VERSION_KEY = '__defamation_version'
HISTORY_KEY = '__defamation_legacy'
RAW_HISTORY_KEY = '__defamation_legacy_raw'
HEADINGS = ('표현과 대상을 알려 주세요', '전달 범위와 사실 확인을 구분해 주세요', '자료와 표현의 배경을 알려 주세요')


def is_new(answers):
    return answers.get(VERSION_KEY, {}).get('value') == '2'


def flatten(pages):
    return {key:value for n in ('1','2','3') for key,value in pages.get(n,{}).items()}


def groups_for(page, answers, *, include_conditional=False):
    c = choice
    if page == 1:
        fields = [
            c('d_role','R · 이 표현과 관련해 어떤 입장인가요?',('표현의 대상이 된 사람','말하거나 게시한 사람','전달받거나 목격한 사람','그 밖의 입장','모름'),unknown=('5',)),
            c('d_q1','Q1 · 어떤 내용의 말이나 게시물이 문제가 되었나요?',('사건·행동에 관한 구체적인 주장','경력·신상에 관한 구체적인 주장','범죄·비위에 관한 구체적인 주장','욕설·의견·평가 중심','사실 주장과 의견이 섞여 있음','해당 표현 없음','모름'),unknown=('7',)),
            c('d_q2','Q2 · 어떤 방식으로 전해졌나요? (복수 선택)',('공개 온라인 게시','단체 채팅방','대면 발언','일대일 메시지·전화','방송·영상·출판물','그 밖의 방식','모름'),multiple=True,exclusive=('6','7'),unknown=('7',)),
            c('d_q3','Q3 · 그 말이나 게시물이 누구에 관한 것인지 다른 사람들이 알아볼 수 있었나요?',('실명·사진 등으로 알아볼 수 있었다고 봄','주변 사정으로 알아볼 수 있었다고 봄','알아보기 어려웠다고 봄','설명이 서로 다름','모름'),unknown=('5',)),
        ]
    elif page == 2:
        fields = [
            c('d_q4','Q4 · 누구에게 공개되거나 전달됐다고 알고 있나요?',('대상 당사자에게만','특정한 한두 사람','단체·모임 구성원','불특정 다수','확인하지 못함','모름'),unknown=('6',)),
            c('d_audience','그 말을 듣거나 전달받은 한두 사람은 말한 사람 또는 말의 대상이 된 사람과 어떤 관계였나요?',('가족·친한 친구 등 가까운 관계','직무상 비밀을 지켜야 하는 관계','그 밖의 관계','관계를 확인하지 못함','모름'),condition=(('d_q4','2'),),optional=True,unknown=('5',)),
            c('d_spread','그 말이나 게시물이 다른 사람에게도 전달될 가능성과 관련해 어떤 상황이 있었나요?',('공개된 장소에서 다른 사람도 들을 수 있었다는 설명','비공개 대화였고 비밀 유지 관계였다는 설명','이후 다른 사람에게 전달됐다는 설명','그런 사정을 확인하지 못함','설명이 서로 다름','모름'),condition=(('d_q4','2'),),optional=True,unknown=('6',)),
            c('d_q5','Q5 · 문제 된 말이나 게시물의 게시 기간이나 반복 여부는 다음 중 어디에 해당하나요?',('일회성 발언','잠시 게시','하루 이상 게시','반복 게시·전달','기억나지 않음','모름'),unknown=('5','6')),
            c('d_q6','Q6 · 내용의 사실 여부를 어떻게 알고 있나요?',('사실에 부합한다고 봄','사실과 다르다고 봄','일부만 사실이라고 봄','확인하지 못함','의견·평가로서 사실 여부를 판단하기 어려움','모름'),unknown=('6',)),
            c('d_truth_source','사실 여부에 관한 답변의 근거는 무엇인가요?',('직접 겪거나 원자료를 확인','당사자에게 들음','다른 사람에게 들음','추측','모름'),condition=(('d_q6','1','2','3'),),optional=True,unknown=('5',)),
            Field('d_date','표현한 날짜 (알 때만 입력)',input_type='date',limit=10,required=False,optional=True,allow_other=False),
        ]
    else:
        purpose_labels=['그 사람에게 직접 들음','자료에 적힌 설명을 확인','다른 사람에게 들음','추측','모름']
        purpose_ids=['2','3','4','5','6']
        if answers.get('d_role',{}).get('value')=='2':
            purpose_labels.insert(0,'표현한 당사자인 내가 설명함');purpose_ids.insert(0,'1')
        fields = [
            c('d_q7','Q7 · 보유하거나 확인할 수 있는 자료는 무엇인가요? (복수 선택)',('게시물·원문 캡처','대화 기록','영상·녹음','목격자 정보','사실 확인 원자료','자료 없음','보유 여부 모름'),multiple=True,exclusive=('6','7'),unknown=('7',)),
            c('d_q8','Q8 · 말하거나 게시한 이유로 확인한 설명은 무엇인가요? (복수 선택)',('개인적 갈등이라는 설명','피해 예방·주의 당부라는 설명','공적 문제 제기라는 설명','정보 전달이라는 설명','설명을 확인하지 못함','모름'),multiple=True,exclusive=('5','6'),unknown=('6',)),
            c('d_purpose_source','그 이유는 어떻게 알게 됐나요?',purpose_labels,ids=purpose_ids,condition=(('d_q8','1','2','3','4'),),optional=True,unknown=('6',)),
            c('d_q9','Q9 · 실제 표현과 전달 경위는 어떻게 확인했나요?',('직접 듣거나 읽음','원문 자료를 확인','당사자에게 들음','다른 사람에게 들음','추측','모름'),unknown=('6',)),
            c('d_material_source','주로 살펴볼 자료 한 건의 원문을 확인했나요?',('원문 직접 확인','내용 전해 들음','내용 확인하지 못함','모름'),condition=(('d_q7','1','2','3','4','5'),),optional=True,unknown=('4',)),
            c('d_material_content','그 자료 한 건에서 확인한 부분은 무엇인가요? (복수 선택)',('표현 내용 자체','앞뒤 맥락·전달 대상','표현한 이유에 대한 설명','요약 설명만 있음','내용을 판단하기 어려움'),multiple=True,exclusive=('4','5'),condition=(('d_q7','1','2','3','4','5'),('d_material_source','1')),optional=True),
            c('d_procedure','처벌을 원하지 않는다는 뜻을 수사기관·법원에 밝혔다고 알고 있나요?',('밝혔다고 알고 있음','합의했지만 처벌 의사 표시는 모름','그런 표시 없다고 알고 있음','확인하지 못함','모름'),optional=True,unknown=('2','5')),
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


UNCONFIRMED = {'d_q4':('5',),'d_q6':('4',),'d_audience':('4',),'d_spread':('4',),'d_q8':('5',),'d_material_source':('3',),'d_material_content':('5',),'d_procedure':('4',)}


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
                elif field.key == 'd_q7' and value == ['6']:
                    state = 'none'
            states[field.key] = dict(label=field.label,state=state,display=display)
    return states


def build_report(pages):
    from case_answers import load_active_pages
    active = load_active_pages('defamation',pages)
    states = states_for(active); answers = flatten(active)
    show = lambda key: states[key]['display']
    labels = dict(next(g[0] for g in groups_for(3,answers) if g[0].key=='d_q7').choice_items)
    evidence = [(int(v)-1,labels[v],None) for v in answers.get('d_q7',{}).get('value',[]) if v not in ('6','7')]
    message = {'none':'자료가 없다고 답했습니다. 다른 곳에도 증거가 없다는 뜻은 아닙니다.',
               'unknown':'자료 보유 여부를 모른다고 답했습니다.','unanswered':'자료 응답은 미입력입니다.'}.get(states['d_q7']['state'])
    return dict(defamation_version=2,title='사용자가 작성한 명예훼손 관련 사건 기록',
                description='사용자 진술이며 실제 표현·진위·전달 범위가 검증되거나 범죄 성립이 판단된 결과가 아닙니다.',
                cards=[('작성자 입장',show('d_role'),'people'),('표현 유형',show('d_q1'),'file'),('전달 방식',show('d_q2'),'chat'),('대상 특정',show('d_q3'),'id')],
                timeline=[('전달 범위',show('d_q4')),('사실 여부에 관한 입장',show('d_q6')),('표현 배경에 관한 설명',show('d_q8'))],
                evidence=evidence,evidence_message=message,
                review={'모르거나 확인하지 못한 항목':[s['label'] for s in states.values() if s['state'] in ('unknown','unconfirmed')]},
                sections=[[(g[0].label,show(g[0].key)) for g in groups_for(n,answers)] for n in range(1,4)],answer_states=states)
