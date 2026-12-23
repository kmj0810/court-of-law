"""Approved choice-only theft form; legacy answers keep their original meanings."""
from copy import deepcopy
from questionnaire import Field

VERSION_KEY = '__theft_version'
HISTORY_KEY = '__theft_legacy'
RAW_HISTORY_KEY = '__theft_legacy_raw'
HEADINGS = ('물건과 당사자, 허락 여부를 알려 주세요', '물건의 규모와 이후 행동을 알려 주세요', '자료와 당사자가 밝힌 설명을 알려 주세요')

def is_new(answers):
    return answers.get(VERSION_KEY, {}).get('value') == '2'

def flatten(pages):
    return {key: value for page in ('1','2','3') for key,value in pages.get(page,{}).items()}

def derived(answers, key):
    def v(name): return answers.get(name,{}).get('value')
    roles=v('t_role') or []
    actions=v('t_q6') or []
    if key=='$actor': return 'yes' if '3' in roles else 'no'
    if key=='$explanation': return 'yes' if '3' in roles or v('t_source') in ('1','2','3') else 'no'
    if key=='$route':
        if '4' in actions and '5' in actions: return 'mixed'
        if '4' in actions: return 'return'
        if '5' in actions: return 'recover'
        return 'none'
    if key=='$many':
        quantity=v('t_quantity')
        if isinstance(quantity,str) and quantity.isascii() and quantity.isdigit():
            return 'yes' if int(quantity)>1 else 'no'
        return 'yes' if v('t_q4') in ('3','4','5') else 'no'
    return v(key)

def active(field, answers):
    for key,*options in field.conditions:
        value=derived(answers,key)
        values=value if isinstance(value,list) else [value]
        if not any(v in options for v in values): return False
    return True

def choice(key,label,options,*,multiple=False,exclusive=(),condition=(),optional=False,unknown=()):
    return Field(key,label,tuple(options),multiple=multiple,allow_other=False,
                 required=not optional,optional=optional,conditions=tuple(condition),
                 standalone_choices=tuple(exclusive),unknown_choices=tuple(unknown))

def groups_for(page,answers,*,include_conditional=False):
    c=choice
    if page==1:
        fields=[
            c('t_role','R · 이 사건에서 해당하는 입장을 모두 골라 주세요.',('소유자','보관·관리자','물건을 가져간 당사자','목격자','가족·지인 등','그 밖의 입장','잘 모름'),multiple=True,exclusive=('6','7'),unknown=('7',)),
            c('t_q1','Q1 · 어떤 물건에 관한 사건인가요?',('현금','휴대전화·전자기기','가방·의류·귀중품','차량·자전거','그 밖의 물건','물건 종류를 모름'),unknown=('6',)),
            c('t_q2','Q2 · 물건을 가져간 사람은 그 물건의 소유자인가요?',('가져간 사람의 단독 소유','다른 사람의 단독 소유','가져간 사람을 포함한 공동 소유','가져간 사람을 제외한 공동 소유','소유권에 다툼이 있음','소유자를 모름'),unknown=('6',)),
            c('t_manager','M · 물건을 가져가기 직전, 누가 그 물건을 보관하거나 관리하고 있었나요?',('가져간 사람','가져간 사람과 다른 소유자','매장 직원 등 맡아 관리하던 사람','그 밖의 사람','여러 사람이 함께 관리','놓여 있었지만 관리자를 모름','당시 상태를 모름'),unknown=('6','7')),
            c('t_q3','Q3 · 물건을 가져가는 것에 대해 허락이 있었다고 알고 있나요?',('허락이 없었음','허락이 있었음','허락 범위가 불분명함','모름','설명이 서로 다름'),unknown=('4',)),
            c('t_p1','P1 · 누가 허락했다고 알고 있나요?',('소유자','보관·관리자','그 밖의 사람','누군지 모름'),condition=(('t_q3','2','3'),),unknown=('4',)),
            c('t_p2','P2 · 어떤 행동까지 허락했다고 알고 있나요?',('그 자리에서 사용','밖으로 가져가 잠깐 사용','보관','판매·양도','돌려주지 않고 가지는 것','범위를 모름','설명이 서로 다름'),multiple=True,exclusive=('6','7'),condition=(('t_q3','2','3'),),unknown=('6',)),
            c('t_p3','P3 · 허락 여부는 어떻게 알게 되었나요?',('내가 허락하거나 거절함','관련 당사자에게 직접 들음','자료 원문에서 봄','다른 사람에게 전해 들음','정황을 보고 추측함','출처가 섞이거나 불명확함'),condition=(('t_q3','2','3','5'),)),
        ]
    elif page==2:
        route=derived(answers,'$route')
        fields=[
            c('t_q4','Q4 · 물건의 수량과 사건 당시 전체 가치는 어느 정도인가요?',('1개·10만 원 미만','1개·10만 원 이상','여러 개·10만 원 미만','여러 개·10만 원 이상','모름'),unknown=('5',)),
            Field('t_quantity','정확한 수량 (개)',numeric=True,minimum=1,limit=15,required=False,optional=True,allow_other=False),
            Field('t_value','사건 당시 물건 전체 가치 (원)',numeric=True,minimum=0,limit=15,required=False,optional=True,allow_other=False),
            c('t_q5','Q5 · 어디에 있던 물건인가요?',('집·주거지','상점·사업장','학교·직장','거리·공공장소','그 밖의 장소','모름'),unknown=('6',)),
            c('t_when','사건이 발생한 시점을 어느 정도 알고 있나요?',('날짜를 앎','연·월만 앎','기억나지 않음','알지 못함'),unknown=('3','4')),
            Field('t_date','사건 발생 날짜',input_type='date',limit=10,required=True,allow_other=False,conditions=(('t_when','1'),)),
            Field('t_month','사건 발생 연·월',input_type='month',limit=7,required=True,allow_other=False,conditions=(('t_when','2'),)),
            c('t_q6','Q6 · 물건을 가져간 뒤에 있었던 일을 모두 골라 주세요.',('보관함','사용함','판매·양도함','가져간 사람이 돌려주거나 돌려놓음','소유자·관리자가 직접 찾아 회수함','소비·훼손함','이후 행동을 모름','설명이 서로 다름'),multiple=True,exclusive=('7','8'),unknown=('7',)),
            c('t_b1','B1 · 가져간 사람은 어떻게 돌려주거나 돌려놓았나요?',('소유자에게 직접 전달','관리자에게 전달','원래 자리에 놓음','다른 장소에 놓음','방법을 모름','설명이 서로 다름'),condition=(('$route','return'),),unknown=('5',)),
            c('t_b2','B2 · 가져간 때부터 소유자·관리자가 다시 확보한 때까지 얼마나 지났나요?' if route=='recover' else 'B2 · 가져간 때부터 돌려주거나 돌려놓은 때까지 얼마나 지났나요?',('1시간 미만','1시간 이상~3시간 미만','3시간 이상~24시간 미만','24시간 이상','기억나지 않음','알지 못함'),condition=(('$route','return','recover'),),unknown=('5','6')),
            c('t_b3','B3 · 가져간 물건을 모두 돌려받거나 되찾았나요?',('전부','일부','돌아온 것은 있지만 범위를 모름'),condition=(('$route','return','recover'),('$many','yes')),unknown=('3',)),
            c('t_u','U · 사용 전후 물건의 상태는 어떻게 달라졌나요?',('눈에 띄는 변화 없음','일부 소모·손상','사용할 수 없게 됨','비교·확인하지 못함','모름'),condition=(('t_q6','2','6'),),optional=True,unknown=('4','5')),
            c('t_b4','B4 · 놓아둔 사실을 소유자나 관리자에게 알렸나요?',('알림','알리지 않음','알렸는지 모름'),condition=(('$route','return'),('t_b1','3','4')),optional=True,unknown=('3',)),
        ]
    else:
        fields=[
            c('t_q7','Q7 · 보유하거나 직접 확인할 수 있는 자료는 무엇인가요?',('CCTV·영상','사진','구매 영수증·소유 증빙','목격자 정보','메시지·대화 기록','자료 없음','보유 여부 모름'),multiple=True,exclusive=('6','7'),unknown=('7',)),
            c('t_source','S · 물건을 가져간 사람의 설명을 어떻게 알게 되었나요?',('당사자에게 직접 들음','자료 원문에서 봄','다른 사람에게 전해 들음','정황을 보고 추측함','설명을 확인한 적 없음','출처가 섞이거나 불명확함'),condition=(('$actor','no'),)),
            c('t_q8a','Q8-A · 물건을 가져간 사람은 그 물건의 소유관계를 어떻게 설명했나요?',('자기 단독 소유로 생각했다고 함','공동 소유로 생각했다고 함','다른 사람 소유임을 알고 있었다고 함','누구 소유인지 몰랐다고 함','이 부분의 설명은 확인하지 못함','설명이 서로 다름'),condition=(('$explanation','yes'),),unknown=('5',)),
            c('t_q8b','Q8-B · 가져간 이유로 밝힌 내용을 모두 골라 주세요.',('잠깐 사용','보관','계속 가지고 사용','판매·양도','받을 돈이나 권리 확보','주인에게 돌려주기 위해 옮김','선택지에 해당하는 설명 없음','설명을 확인하지 못함','설명이 서로 다름'),multiple=True,exclusive=('7','8','9'),condition=(('$explanation','yes'),),unknown=('8',)),
            c('t_q9','Q9 · 이 사건에 다음 상황이 포함되어 있나요?',('야간에 주거지·건물 등에 들어감','문·잠금장치 등을 손상함','여러 사람이 함께 관여함','흉기 휴대','사람을 때리거나 위협함','비슷한 행동이 여러 차례 있었음','해당 없음','모름'),multiple=True,exclusive=('7','8'),unknown=('8',)),
        ]
    return [[field] for field in fields if include_conditional or active(field,answers)]

def conflicts(answers):
    value=lambda key:answers.get(key,{}).get('value')
    errors={};band=value('t_q4');quantity=value('t_quantity');amount=value('t_value')
    if quantity and quantity.isascii() and quantity.isdigit() and band in ('1','2','3','4'):
        if (int(quantity)==1) != (band in ('1','2')):
            errors['t_quantity']='수량 구간과 정확한 수량이 다릅니다. 구간 또는 수량을 확인해 주세요.'
    if amount and amount.isascii() and amount.isdigit() and band in ('1','2','3','4'):
        if (int(amount)<100000) != (band in ('1','3')):
            errors['t_value']='금액 구간과 정확한 전체 가치가 다릅니다. 구간 또는 금액을 확인해 주세요.'
    return errors

def merge_page(pages,page,current,*,raw_history=None):
    result=deepcopy(pages);first=result.setdefault('1',{})
    if not is_new(first) and pages:
        first[HISTORY_KEY]={'value':deepcopy(pages)}
        if raw_history is not None:first[RAW_HISTORY_KEY]={'value':raw_history}
    first[VERSION_KEY]={'value':'2'}
    keys={f.key for group in groups_for(page,flatten(result),include_conditional=True) for f in group}
    result.setdefault(str(page),{})
    for key in keys:result[str(page)].pop(key,None)
    result[str(page)].update(deepcopy(current))
    for _ in range(3):
        answers=flatten(result)
        for number in range(1,4):
            for group in groups_for(number,answers,include_conditional=True):
                field=group[0]
                if not active(field,answers):result.get(str(number),{}).pop(field.key,None)
    return result

def legacy_pages(pages):
    return pages.get('1',{}).get(HISTORY_KEY,{}).get('value',{}) if is_new(pages.get('1',{})) else pages

def states_for(pages):
    answers=flatten(pages);states={}
    for number in range(1,4):
        for group in groups_for(number,answers,include_conditional=True):
            f=group[0];v=answers.get(f.key,{}).get('value');values=v if isinstance(v,list) else [v]
            if not active(f,answers):state='uncollected';display='현재 조건에서 수집하지 않음'
            elif v in (None,'',[]):state='unanswered';display='미입력'
            else:
                display=' / '.join(dict(f.choice_items)[x] for x in values) if f.options else v
                state='unknown' if any(x in f.unknown_choices for x in values) else 'answered'
                if f.key=='t_q7' and v==['6']:state='none'
            states[f.key]={'state':state,'display':display,'label':f.label}
    return states

def build_report(pages):
    from case_answers import load_active_pages
    active_pages=load_active_pages('theft',pages);answers=flatten(active_pages);states=states_for(active_pages)
    show=lambda key:states[key]['display']
    sections=[]
    for page in range(1,4):sections.append([(g[0].label,show(g[0].key)) for g in groups_for(page,answers)])
    materials=answers.get('t_q7',{}).get('value',[])
    labels=dict(next(g[0] for g in groups_for(3,answers) if g[0].key=='t_q7').choice_items)
    evidence=[(int(v)-1,labels[v],None) for v in materials if v not in ('6','7')]
    message={'none':'자료가 없다고 답했습니다. 사건 전체에 증거가 없다는 뜻은 아닙니다.','unknown':'자료 보유 여부를 모른다고 답했습니다.','unanswered':'자료에 관한 답변은 미입력입니다.'}.get(states['t_q7']['state'])
    review={'모르거나 확인하지 못한 항목':[s['label'] for s in states.values() if s['state']=='unknown'],
            '입력하지 않은 항목':[s['label'] for s in states.values() if s['state']=='unanswered']}
    route=derived(answers,'$route')
    if route=='mixed':review['반환·회수 경위 확인']=['반환과 회수가 함께 선택되었습니다. 서로 다른 물건·시점의 행동을 하나의 반환 사실로 합치지 않습니다.']
    for key,error in conflicts(answers).items():review.setdefault('답변 확인 필요',[]).append(error)
    return dict(theft_version=2,title='사용자가 작성한 절도 관련 사건 기록',
                description='사용자 답변을 정리한 기록입니다. 소유·허락·당사자의 설명과 자료는 검증된 사실이 아니며, 절도 성립이나 유무죄를 판단하지 않았습니다.',
                cards=[('작성자 입장',show('t_role'),'people'),('물건 종류',show('t_q1'),'box'),('소유 관계에 관한 응답',show('t_q2'),'person'),('허락에 관한 응답',show('t_q3'),'shield')],
                timeline=[('당시 보관·관리',show('t_manager')),('이후 행동',show('t_q6')),('반환·회수 경로',{'return':'가져간 사람이 돌려주거나 돌려놓았다는 응답','recover':'소유자·관리자가 직접 회수했다는 응답','mixed':'반환과 회수 모두 응답 — 경위 구분 필요','none':'반환·회수에 관한 응답 없음'}[route])],
                review=review,evidence=evidence,evidence_message=message,sections=sections,answer_states=states)
