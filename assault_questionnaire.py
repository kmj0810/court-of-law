"""Choice-only assault form. New keys never reinterpret legacy q1-q9."""
from copy import deepcopy
from questionnaire import Field, is_active

VERSION_KEY = '__assault_version'
HISTORY_KEY = '__assault_legacy'
RAW_HISTORY_KEY = '__assault_legacy_raw'
HEADINGS = ('당사자와 행동을 알려 주세요', '당시 상황과 결과를 알려 주세요', '자료와 설명을 구분해 주세요')


def is_new(answers):
    return answers.get(VERSION_KEY, {}).get('value') == '2'


def flatten(pages):
    return {k: v for n in ('1','2','3') for k,v in pages.get(n, {}).items()}


def choice(key, label, options, *, multiple=False, exclusive=(), condition=(), optional=False, unknown=(), ids=()):
    return Field(key, label, tuple(options), multiple=multiple, standalone_choices=tuple(exclusive),
                 conditions=tuple(condition), optional=optional, required=not optional,
                 unknown_choices=tuple(unknown), allow_other=False, option_ids=tuple(ids))


def groups_for(page, answers, *, include_conditional=False):
    c = choice
    if page == 1:
        fields = [
            c('a_role','R · 이번 폭행 사건에서 어떤 입장이신가요?',('행위를 받은 사람','행위를 한 사람','양쪽의 행동에 관여한 사람','목격자','그 밖의 입장','모름'),unknown=('6',)),
            c('a_q1','Q1 · 어떤 행동이 있었다고 알고 있나요? (복수 선택)',('밀침·잡아당김','뺨 때림·주먹질','발로 참','물건을 던지거나 휘두름','선택지에 해당하는 행동 없음','모름','신체에 대한 행동이 없었다고 봄'),multiple=True,exclusive=('5','6','7'),unknown=('6',)),
            c('a_contact','물건이나 그 파편이 몸에 닿았나요?',('닿았다고 알고 있음','닿지 않았다고 알고 있음','모름','설명이 서로 다름'),condition=(('a_q1','4'),),unknown=('3',)),
            c('a_q2','Q2 · 신체적 행동을 한 사람과 그 대상이 된 사람은 어떤 관계인가요?',('가족·친척','친구·지인','직장·학교 관계','모르는 사람','그 밖의 관계','모름'),unknown=('6',)),
            c('a_family','행위를 받은 사람은 행위를 한 사람의 부모·조부모 등인가요?',('본인의 부모·조부모 등','배우자의 부모·조부모 등','그 밖의 가족 관계','모름'),condition=(('a_q2','1'),),unknown=('4',)),
            c('a_q3','Q3 · 이번 사건에서 신체적 행동이 있었을 당시 상황은 어떠했다고 알고 있나요?',('일방적인 행동','서로 신체적 행동이 오감','상대의 행동을 막는 과정','우발적인 접촉','모름','설명이 서로 다름'),unknown=('5',)),
        ]
    elif page == 2:
        fields = [
            c('a_q4','Q4 · 이번 사건에서 때리거나 미는 등의 신체적 행동은 몇 차례 있었나요?',('1회','2~3회','4회 이상','여러 날 반복','기억나지 않음','모름'),unknown=('5','6')),
            c('a_q5','Q5 · 어디에서 발생했나요?',('집·실내','직장·학교','거리·공공장소','음식점·유흥시설','그 밖의 장소','모름'),unknown=('6',)),
            Field('a_date','발생 날짜 (알 때만 입력)',input_type='date',limit=10,required=False,optional=True,allow_other=False),
            c('a_q6','Q6 · 신체적 행동 이후 부상·통증이나 진료·치료에 관해 무엇을 알고 있나요?',('눈에 띄는 부상 없음','통증·멍 등 발생','병원 진료·치료를 받음','부상 여부를 확인하지 못함','모름'),unknown=('4','5')),
            c('a_medical','진료·진단 내용을 어떻게 알게 되었나요?',('진료 기록 원문 확인','다른 사람에게 전해 들음','직접 확인하지 못함','모름'),condition=(('a_q6','2','3'),),optional=True,unknown=('3','4')),
            c('a_cause','부상과 이번 행동의 관련성에 대해 알고 있는 범위는 무엇인가요?',('행동 직후 증상을 알았지만 원인은 별도 확인 필요','다른 원인도 가능하다는 설명이 있음','관련성에 관한 설명이 서로 다름','모름'),condition=(('a_q6','2','3'),),optional=True,unknown=('4',)),
        ]
    else:
        sources = ['행위를 한 사람에게 직접 들음','자료 원문에서 봄','다른 사람에게 전해 들음','정황을 보고 추측함','설명을 확인한 적 없음','모름']
        ids = [str(n) for n in range(1,7)]
        if answers.get('a_role',{}).get('value') == '2':
            sources.append('내가 한 행동의 이유를 직접 설명함'); ids.append('7')
        procedure_options = ['기록 원문에서 확인','당사자에게 직접 들음','다른 사람에게 전해 들음','확인할 수 없음']
        procedure_ids = ['2','3','4','5']
        if answers.get('a_role',{}).get('value') == '1':
            procedure_options.insert(0,'내가 행위를 받은 당사자로서 직접 표시함')
            procedure_ids.insert(0,'1')
        fields = [
            c('a_q7','Q7 · 가지고 있거나 확인할 수 있는 자료는 무엇인가요?',('CCTV·영상','사진','목격자 정보','진료 기록','메시지·녹음','자료 없음','보유 여부 모름'),multiple=True,exclusive=('6','7'),unknown=('7',)),
            c('a_q8','Q8 · 신체적 행동이 발생하기 직전, 그 행동을 받은 사람은 무엇을 했다고 알고 있나요?',('먼저 신체적 행동을 했다는 설명','말다툼만 있었다는 설명','방어하거나 피하려 했다는 설명','별다른 행동이 없었다는 설명','모름','설명이 서로 다름'),unknown=('5',)),
            c('a_source','Q9 · 신체적 행동을 한 사람이 밝힌 이유를 어떻게 알게 되었나요?',sources,ids=ids,unknown=('6',)),
            c('a_reason','그 사람은 행동한 이유를 어떻게 설명했나요? (복수 선택)',('자신의 몸을 방어하려고','다른 사람을 보호하려고','붙잡힌 상태에서 벗어나려고','다툼을 말리려고','공격할 목적이 아니었다고','선택지에 해당하는 설명 없음','이유에 대한 설명은 확인하지 못함','설명이 서로 다름'),multiple=True,exclusive=('6','7','8'),condition=(('a_source','1','2','3','7'),),unknown=('7',)),
            c('a_special','다음과 같은 사정이 있었나요?',('여러 사람이 함께 위협적인 행동을 함','다칠 수 있는 물건을 휴대하거나 사용함','해당 없음','모름'),multiple=True,exclusive=('3','4'),optional=True,unknown=('4',)),
            c('a_procedure','행위를 받은 사람이 처벌을 원하지 않는다고 명확히 밝힌 적이 있나요?',('수사기관이나 법원에 전달했다고 알고 있음','당사자에게만 말했다고 알고 있음','합의했지만 처벌 의사 표현은 모름','그런 표현을 한 적 없다고 알고 있음','모름','설명이 서로 다름'),optional=True,unknown=('3','5')),
            c('a_proc_when','수사기관·법원에 그 뜻을 전한 시점은 언제인가요?',('기소 전 수사 중','기소 후 1심 판결 선고 전','1심 판결 선고 후','시점을 모름'),condition=(('a_procedure','1'),),optional=True,unknown=('4',)),
            c('a_proc_source','그 의사표시를 어떻게 확인했나요?',procedure_options,ids=procedure_ids,condition=(('a_procedure','1'),),optional=True,unknown=('5',)),
        ]
    return [[f] for f in fields if include_conditional or is_active(f, answers)]


def merge_page(pages, page, current, raw_history=None):
    result = deepcopy(pages)
    first = result.setdefault('1', {})
    if not is_new(first) and pages:
        first[HISTORY_KEY] = {'value':deepcopy(pages)}
        if raw_history is not None:
            first[RAW_HISTORY_KEY] = {'value':raw_history}
    first[VERSION_KEY] = {'value':'2'}
    fields = [g[0] for g in groups_for(page, flatten(result), include_conditional=True)]
    target = result.setdefault(str(page), {})
    for f in fields:
        target.pop(f.key, None)
    target.update(deepcopy(current))
    for _ in range(3):
        answers = flatten(result)
        for n in range(1,4):
            for group in groups_for(n, answers, include_conditional=True):
                f = group[0]
                stored = answers.get(f.key,{}).get('value')
                selected = stored if isinstance(stored,list) else [stored]
                invalid_choice = f.options and stored is not None and any(v not in f.choice_ids for v in selected)
                if not is_active(f, answers) or invalid_choice:
                    result.get(str(n),{}).pop(f.key,None)
        if answers.get('a_role',{}).get('value') != '2' and answers.get('a_source',{}).get('value') == '7':
            result.get('3',{}).pop('a_source',None)
    return result


def legacy_pages(pages):
    return pages.get('1',{}).get(HISTORY_KEY,{}).get('value',{}) if is_new(pages.get('1',{})) else pages


def states_for(pages):
    answers = flatten(pages)
    states = {}
    for page in range(1,4):
        for group in groups_for(page, answers, include_conditional=True):
            f = group[0]; value = answers.get(f.key,{}).get('value')
            values = value if isinstance(value,list) else [value]
            if not is_active(f, answers):
                state,display = 'uncollected','현재 조건에서 수집하지 않음'
            elif value in (None,'',[]):
                state,display = 'unanswered','미입력'
            else:
                display = ' / '.join(dict(f.choice_items)[v] for v in values) if f.options else value
                state = 'unknown' if any(v in f.unknown_choices for v in values) else 'answered'
                if f.key=='a_q7' and value==['6']:state='none'
            states[f.key] = dict(label=f.label,state=state,display=display)
    return states


def build_report(pages):
    from case_answers import load_active_pages
    active = load_active_pages('assault',pages); states = states_for(active); answers=flatten(active)
    show = lambda k:states[k]['display']
    sections = [[(g[0].label,show(g[0].key)) for g in groups_for(n,answers)] for n in range(1,4)]
    material_field = next(g[0] for g in groups_for(3,answers) if g[0].key=='a_q7')
    labels = dict(material_field.choice_items)
    evidence = [(int(v)-1,labels[v],None) for v in answers.get('a_q7',{}).get('value',[]) if v not in ('6','7')]
    message = {'none':'자료가 없다고 답했습니다. 다른 곳에도 증거가 없다는 뜻은 아닙니다.','unknown':'자료 보유 여부를 모른다고 답했습니다.','unanswered':'자료에 관한 답변은 미입력입니다.'}.get(states['a_q7']['state'])
    return dict(assault_version=2,title='사용자가 작성한 폭행 관련 사건 기록',
                description='사용자 진술을 정리한 기록입니다. 실제 행위·설명·자료를 검증하거나 폭행·상해 성립을 판단한 결과가 아닙니다.',
                cards=[('작성자 입장',show('a_role'),'people'),('정리할 행동',show('a_q1'),'file'),('당사자 관계',show('a_q2'),'people'),('당시 상황',show('a_q3'),'scales')],
                timeline=[('행동 횟수',show('a_q4')),('장소',show('a_q5')),('행동 후 상태',show('a_q6'))],
                evidence=evidence,evidence_message=message,
                review={'모르거나 확인하지 못한 항목':[s['label'] for s in states.values() if s['state']=='unknown']},
                sections=sections,answer_states=states)
