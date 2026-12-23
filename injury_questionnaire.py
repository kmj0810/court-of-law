"""Versioned, choice-only injury inputs; legacy answers are never remapped."""
from copy import deepcopy
from questionnaire import Field, is_active
from assault_questionnaire import choice

VERSION_KEY = '__injury_version'
HISTORY_KEY = '__injury_legacy'
RAW_HISTORY_KEY = '__injury_legacy_raw'
HEADINGS = ('부상과 관련 행동을 알려 주세요', '치료와 생활 영향을 알려 주세요', '원인과 자료를 구분해 주세요')


def is_new(answers):
    return answers.get(VERSION_KEY, {}).get('value') == '2'


def flatten(pages):
    return {k: v for n in ('1', '2', '3') for k, v in pages.get(n, {}).items()}


def groups_for(page, answers, *, include_conditional=False):
    c = choice
    if page == 1:
        fields = [
            c('i_role', 'R · 이번 상해 사건에서 어떤 입장이신가요?', ('행위를 받은 사람', '행위를 한 사람', '양쪽 행동에 관여한 사람', '목격자', '그 밖의 입장', '모름'), unknown=('6',)),
            c('i_q1', 'Q1 · 어떤 부상이나 증상이 있었다고 알고 있나요? (복수 선택)', ('타박상·멍·통증', '찢어짐·출혈', '골절·탈구', '화상 등 다른 신체 손상', '부상이나 증상이 없다고 알고 있음', '부상 여부를 확인하지 못함', '모름'), multiple=True, exclusive=('5','6','7'), unknown=('7',)),
            c('i_q2', 'Q2 · 부상이나 증상에 어떤 행동이 관련됐다고 알고 있나요?', ('주먹·발 등으로 때림', '밀침·넘어뜨림·잡아당김', '물건을 사용한 행동', '여러 행동이 겹침', '선택지에 해당하는 행동 없음', '관련 행동이 없었다고 봄', '모름'), multiple=True, exclusive=('5','6','7'), unknown=('7',)),
            c('i_q3', 'Q3 · 행위를 한 사람과 받은 사람의 관계는 무엇인가요?', ('가족·친척', '친구·지인', '직장·학교 관계', '모르는 사람', '그 밖의 관계', '모름'), unknown=('6',)),
            c('i_family', '행위를 받은 사람은 행위를 한 사람의 부모·조부모 등인가요?', ('본인의 부모·조부모 등', '배우자의 부모·조부모 등', '그 밖의 가족 관계', '모름'), condition=(('i_q3','1'),), optional=True, unknown=('4',)),
        ]
    elif page == 2:
        fields = [
            c('i_q4', 'Q4 · 진료나 치료를 어느 정도 받았다고 알고 있나요?', ('진료받지 않음', '당일 진료만 받음', '통원 치료', '입원·수술', '현재도 치료 중', '모름', '진료 여부를 확인하지 못함'), unknown=('6',)),
            c('i_treatment', '어떤 진료·치료를 받았다고 알고 있나요? (복수 선택)', ('약 처방·투약', '상처 소독·봉합 등 처치', '물리치료·재활', '수술', '검사만 받았다고 알고 있음', '내용을 확인하지 못함', '모름'), multiple=True, exclusive=('5','6','7'), condition=(('i_q4','2','3','4','5'),), optional=True, unknown=('7',)),
            c('i_q5', 'Q5 · 일상생활에 어떤 영향이 있었다고 알고 있나요?', ('거의 영향 없음', '일시적인 통증·불편', '일·학업 등 생활에 지장', '장기간 기능 제한', '모름', '영향을 확인하지 못함'), unknown=('5',)),
            c('i_q6', 'Q6 · 당시 상황은 어떠했다고 알고 있나요?', ('말다툼 중', '일방적인 행동', '서로 몸싸움 중', '방어·회피 과정', '선택지에 해당하는 상황 없음', '모름', '설명이 서로 다름'), unknown=('6',)),
            Field('i_date', '발생 날짜 (알 때만 입력)', input_type='date', limit=10, required=False, optional=True, allow_other=False),
        ]
    else:
        sources = ['당사자에게 직접 들음','설명 자료 원문에서 봄','다른 사람에게 전해 들음','정황을 보고 추측함','설명을 확인한 적 없음','모름']
        ids = [str(n) for n in range(1,7)]
        if answers.get('i_role', {}).get('value') == '2':
            sources.append('내가 한 행동의 이유를 직접 설명함'); ids.append('7')
        fields = [
            c('i_q7', 'Q7 · 가지고 있거나 확인할 수 있는 자료는 무엇인가요? (복수 선택)', ('진단서·진료 기록', '부상 사진', 'CCTV·영상', '목격자 정보', '메시지·녹음', '자료 없음', '보유 여부 모름'), multiple=True, exclusive=('6','7'), unknown=('7',)),
            c('i_q8', 'Q8 · 부상·증상을 확인한 시점이나 원인에 대해 무엇을 알고 있나요?', ('행동 직후 증상을 확인했다고 알고 있음', '시간이 지난 뒤 증상을 확인했다고 알고 있음', '다른 원인도 가능하다는 설명이 있음', '원인에 관한 설명이 서로 다름', '모름', '관계를 확인하지 못함'), unknown=('5',)),
            c('i_q9', 'Q9 · 앞서 답한 부상이나 증상, 그 원인에 관한 정보는 어떻게 알게 되었나요?', ('내가 겪은 일을 직접 설명함', '자료 원문에서 확인', '당사자에게 직접 들음', '다른 사람에게 전해 들음', '정황을 보고 추측함', '모름'), unknown=('6',)),
            c('i_record_source', '관련 진료 자료 중 한 건의 내용을 어떻게 알게 되었나요?', ('원문을 직접 확인', '다른 사람에게 전해 들음', '내용은 확인하지 못함', '모름'), condition=(('i_q7','1'),), optional=True, unknown=('4',)),
            c('i_record_content', '그 진료 자료 한 건에는 어떤 내용이 있나요? (복수 선택)', ('검사·관찰 소견이 적혀 있음', '통증 등 본인이 호소한 증상이 적혀 있음', '이번 행동과 부상의 관련성을 설명한 기재가 있음', '원인을 정하기 어렵다는 기재가 있음', '선택지에 해당하는 기재 없음', '기재 내용을 판단하기 어려움'), multiple=True, exclusive=('5','6'), condition=(('i_q7','1'),('i_record_source','1')), optional=True),
            c('i_record_when', '그 진료 자료는 사건 발생일과 비교해 언제 발급되었나요?', ('같은 날 또는 다음 날', '그 이후', '모름'), condition=(('i_q7','1'),('i_record_source','1')), optional=True, unknown=('3',)),
            c('i_explain_source', '행위를 한 사람의 이유 설명을 어떻게 알게 되었나요?', sources, ids=ids, optional=True, unknown=('6',)),
            c('i_reason', '그 사람은 행동한 이유를 어떻게 설명했나요? (복수 선택)', ('자신의 몸을 방어하려고', '다른 사람을 보호하려고', '붙잡힌 상태에서 벗어나려고', '다툼을 말리려고', '공격할 목적이 아니었다고', '선택지에 해당하는 설명 없음', '이유 설명을 확인하지 못함', '설명이 서로 다름'), multiple=True, exclusive=('6','7','8'), condition=(('i_explain_source','1','2','3','7'),), optional=True),
            c('i_special', '다음 사정이 있었나요? (복수 선택)', ('여러 사람이 함께 위협적인 행동을 함', '다칠 수 있는 물건을 휴대하거나 사용함', '해당 없음', '모름'), multiple=True, exclusive=('3','4'), optional=True, unknown=('4',)),
        ]
    return [[f] for f in fields if include_conditional or is_active(f, answers)]


def merge_page(pages, page, current, raw_history=None):
    result = deepcopy(pages)
    first = result.setdefault('1', {})
    if not is_new(first) and pages:
        first[HISTORY_KEY] = {'value': deepcopy(pages)}
        if raw_history is not None:
            first[RAW_HISTORY_KEY] = {'value': raw_history}
    first[VERSION_KEY] = {'value': '2'}
    target = result.setdefault(str(page), {})
    for group in groups_for(page, flatten(result), include_conditional=True):
        target.pop(group[0].key, None)
    target.update(deepcopy(current))
    for _ in range(3):
        answers = flatten(result)
        for n in range(1,4):
            for (field,) in groups_for(n, answers, include_conditional=True):
                value = answers.get(field.key, {}).get('value')
                values = value if isinstance(value, list) else [value]
                invalid = field.options and value is not None and any(v not in field.choice_ids for v in values)
                if not is_active(field, answers) or invalid:
                    result.get(str(n), {}).pop(field.key, None)
    return result


def legacy_pages(pages):
    return pages.get('1', {}).get(HISTORY_KEY, {}).get('value', {}) if is_new(pages.get('1', {})) else pages


UNCONFIRMED = {'i_q1':('6',),'i_q4':('7',),'i_q5':('6',),'i_q8':('6',),
               'i_treatment':('6',),'i_record_source':('3',),'i_record_content':('6',),'i_reason':('7',)}


def states_for(pages):
    answers = flatten(pages)
    states = {}
    for n in range(1,4):
        for (field,) in groups_for(n, answers, include_conditional=True):
            value = answers.get(field.key, {}).get('value')
            values = value if isinstance(value, list) else [value]
            if not is_active(field, answers):
                state, display = 'uncollected', '현재 조건에서 수집하지 않음'
            elif value in (None, '', []):
                state, display = 'unanswered', '미입력'
            else:
                display = ' / '.join(dict(field.choice_items)[v] for v in values) if field.options else value
                state = 'answered'
                if any(v in field.unknown_choices for v in values):
                    state = 'unknown'
                elif any(v in UNCONFIRMED.get(field.key, ()) for v in values):
                    state = 'unconfirmed'
                elif field.key == 'i_q7' and value == ['6']:
                    state = 'none'
            states[field.key] = dict(label=field.label, state=state, display=display)
    return states


def build_report(pages):
    from case_answers import load_active_pages
    active = load_active_pages('injury', pages)
    states = states_for(active); answers = flatten(active)
    show = lambda key: states[key]['display']
    sections = [[(g[0].label, show(g[0].key)) for g in groups_for(n, answers)] for n in range(1,4)]
    labels = dict(next(g[0] for g in groups_for(3, answers) if g[0].key == 'i_q7').choice_items)
    evidence = [(int(v)-1, labels[v], None) for v in answers.get('i_q7', {}).get('value', []) if v not in ('6','7')]
    message = {'none':'자료가 없다고 답했습니다. 다른 곳에도 증거가 없다는 뜻은 아닙니다.',
               'unknown':'자료 보유 여부를 모른다고 답했습니다.', 'unanswered':'자료에 관한 답변은 미입력입니다.'}.get(states['i_q7']['state'])
    return dict(injury_version=2, title='사용자가 작성한 상해 관련 사건 기록',
                description='사용자 진술을 정리한 기록입니다. 부상·원인·자료를 검증하거나 상해 성립을 판단한 결과가 아닙니다.',
                cards=[('작성자 입장',show('i_role'),'people'),('부상·증상',show('i_q1'),'medical'),('관련 행동',show('i_q2'),'hand'),('치료 상태',show('i_q4'),'bed')],
                timeline=[('당시 상황',show('i_q6')),('일상생활 영향',show('i_q5')),('증상 확인·원인 설명',show('i_q8'))],
                evidence=evidence,evidence_message=message,
                review={'모르거나 확인하지 못한 항목':[s['label'] for s in states.values() if s['state'] in ('unknown','unconfirmed')]},
                sections=sections,answer_states=states)
