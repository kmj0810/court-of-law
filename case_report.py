"""Rule-based presentation of saved answers for the case report."""

from crimes import CRIME_TYPES
from questionnaire import fields_for
from case_answers import NOT_PROVIDED, fraud_answer_states

UNKNOWN = "확인되지 않음"
# Choice IDs follow questionnaire_content.py. These are display rules only.
CARD_FIELDS = {
    "fraud": (("상대방", "q2", "people"), ("거래 종류", "q1", "link"), ("전달한 것", "q3", "coins")),
    "theft": (("물건 종류", "q1", "box"), ("소유 관계", "q2", "person"), ("허락 여부", "q3", "shield")),
    "assault": (("신체적 행동", "q1", "hand"), ("상대방 관계", "q2", "people"), ("당시 상황", "q3", "arrows")),
    "injury": (("부상 종류", "q1", "medical"), ("발생 원인", "q2", "pulse"), ("치료 상태", "q4", "bed")),
    "intimidation": (("위협 내용", "q1", "warning"), ("전달 방식", "q2", "chat"), ("상대방 관계", "q3", "people")),
    "defamation": (("표현 내용", "q1", "file"), ("전달 방식", "q2", "alert"), ("대상 특정 여부", "q3", "id")),
}
TIMELINE_FIELDS = {
    "fraud": (("거래 또는 약속", ("q2", "q1")), ("전달 여부", ("q3",)), ("약속 이행", ("q8",))),
    "theft": (("관련 물건과 소유 관계", ("q1", "q2")), ("가져갈 때의 허락", ("q3",)), ("물건의 이후 상태", ("q6",))),
    "assault": (("신체적 행동", ("q1",)), ("당시 상황", ("q3",)), ("행동 이후 상태", ("q6",))),
    "injury": (("부상과 관련 행동", ("q1", "q2")), ("진료·치료", ("q4",)), ("일상생활 영향", ("q5",))),
    "intimidation": (("위협의 내용과 전달 방식", ("q1", "q2")), ("반복 여부", ("q4",)), ("당사자의 반응", ("q8",))),
    "defamation": (("발언이나 게시물", ("q1", "q2")), ("전달 범위", ("q4",)), ("사실 여부에 대한 답변", ("q6",))),
}
REVIEW_FIELDS = {
    "fraud": {"q3": "전달 여부", "q4": "금액 또는 물건 가치", "q5": "거래 시점",
              "attempt_when": "거래 시도 시점", "q8": "약속 이행 여부"},
    "theft": {"q2": "물건의 소유 관계", "q3": "허락 여부 또는 범위", "q4": "수량과 가치",
              "q6": "물건의 현재 소재", "q8": "당시의 인식"},
    "assault": {"q3": "당시 상황", "q4": "행동 횟수", "q6": "부상 여부", "q8": "상대방의 행동"},
    "injury": {"q1": "정확한 부상명", "q2": "부상 원인", "q3": "상대방과의 관계",
               "q5": "일상생활에 미친 영향", "q6": "부상 발생 상황", "q8": "부상과 행동의 관련성"},
    "intimidation": {"q1": "위협의 구체적인 내용", "q4": "위협 횟수",
                     "q6": "위협 표현의 해석", "q8": "위협을 받은 사람의 반응"},
    "defamation": {"q3": "대상 특정 여부", "q4": "전달 범위", "q5": "게시·전달 기간",
                   "q6": "표현 내용의 사실 여부", "q8": "표현의 목적"},
}
UNCERTAINTY_MARKERS = ("모름", "모르겠습니다", "불분명", "기억나지", "확인되지", "확인하지 못함", "불명", "다른 원인")
FRAUD_DEALS = ("", "금전 대여", "물품 거래", "투자·수익 약속", "서비스·계약", "기타 거래 또는 약속", "목록에 해당하지 않는 거래", "거래 유형 모름")
FRAUD_TRANSFERS = ("", "금전", "물건", "금전과 물건", "전달한 것 없음", UNKNOWN)

def answer_details(crime, pages):
    answers = {key: answer for page in pages.values() for key, answer in page.items()}
    values, sections = {}, []
    states = fraud_answer_states(pages) if crime == "fraud" else {}
    for page in range(1, 4):
        rows = []
        for field in fields_for(crime, page, answers):
            saved = answers.get(field.key, {})
            value = saved.get("value")
            labels = []
            if field.options and value:
                positions = value if field.multiple else [value]
                for position in positions:
                    index = int(position) - 1
                    label = dict(field.choice_items)[position]
                    note = saved.get("other") if position in field.other_choices else None
                    labels.append((index, label, note))
                values[field.key] = labels
            display = (" / ".join(f"{label} · {note}" if note else label for _, label, note in labels)
                       if field.options else value)
            if field.key in states and states[field.key]["display"] is not None:
                display = states[field.key]["display"]
            rows.append((field.label, display or "입력하지 않음"))
        sections.append(rows)
    return values, sections


def overview(crime, get, chosen):
    first, second, third = (get(key) for key in ("q1", "q2", "q3"))
    if crime == "fraud":
        deal = FRAUD_DEALS[chosen("q1")] if chosen("q1") else UNKNOWN
        title = f"{deal}에 관한 진술" if deal != UNKNOWN else "거래 또는 약속에 관한 진술"
        if chosen("q2") and deal != UNKNOWN:
            title = f"{second} 상대와 진행한 {deal}에 관한 진술"
        if chosen("q3") in (1, 2, 3):
            item = ("", "돈", "물건", "돈과 물건")[chosen("q3")]
            title = f"{deal}에서 {item}을 건넸다고 답한 사건" if deal != UNKNOWN else title
            if chosen("q2"):
                description = f"상대방과의 관계는 ‘{second}’로 답했고, 거래 또는 약속 과정에서 {item}을 건넸다고 했습니다."
            else:
                description = f"상대방과의 관계는 입력하지 않았습니다. 거래 또는 약속 과정에서 {item}을 건넸다고 했습니다."
        elif chosen("q3") == 4:
            title += " · 금전·물건 전달 없음"
            description = "돈이나 물건을 건네지 않았다고 답했습니다."
        else:
            description = ("돈이나 물건을 건넸는지 잘 모르겠다고 답했습니다."
                           if chosen("q3") == 5 else "돈이나 물건의 전달 여부를 입력하지 않았습니다.")
        return title, description
    if crime == "theft":
        title = f"‘{first}’ 반출에 관한 진술" if first != UNKNOWN else "물건을 가져간 일에 관한 진술"
        return title, f"물건의 소유 관계는 ‘{second}’, 가져갈 때의 허락 여부는 ‘{third}’로 답했습니다."
    if crime == "assault":
        title = f"{first}에 관한 진술" if first != UNKNOWN else "신체적 행동에 관한 진술"
        return title, f"상대방과의 관계는 ‘{second}’, 당시 상황은 ‘{third}’로 답했습니다."
    if crime == "injury":
        title = f"{first} 및 치료에 관한 진술" if first != UNKNOWN else "부상과 치료에 관한 진술"
        return title, f"부상과 관련된 행동은 ‘{second}’, 치료 상태는 ‘{get('q4')}’로 답했습니다."
    if crime == "intimidation":
        title = f"위협 표현 ‘{first}’에 관한 진술" if first != UNKNOWN else "위협 표현에 관한 진술"
        return title, f"전달 방식은 ‘{second}’, 상대방과의 관계는 ‘{third}’로 답했습니다."
    title = f"‘{first}’ 표현에 관한 진술" if first != UNKNOWN else "발언이나 게시물에 관한 진술"
    return title, f"전달 방식은 ‘{second}’, 대상을 알아볼 수 있었는지는 ‘{third}’로 답했습니다."


def build_report(crime, pages):
    if crime == "defamation" and pages.get("1", {}).get("__defamation_version", {}).get("value") == "2":
        from defamation_questionnaire import build_report as defamation_report
        return defamation_report(pages)
    if crime == "intimidation" and pages.get("1", {}).get("__intimidation_version", {}).get("value") == "2":
        from intimidation_questionnaire import build_report as intimidation_report
        return intimidation_report(pages)
    if crime == "injury" and pages.get("1", {}).get("__injury_version", {}).get("value") == "2":
        from injury_questionnaire import build_report as injury_report
        return injury_report(pages)
    if crime == "assault" and pages.get("1", {}).get("__assault_version", {}).get("value") == "2":
        from assault_questionnaire import build_report as assault_report
        return assault_report(pages)
    if crime == "theft" and pages.get("1", {}).get("__theft_version", {}).get("value") == "2":
        from theft_questionnaire import build_report as theft_report
        return theft_report(pages)
    values, sections = answer_details(crime, pages)
    states = fraud_answer_states(pages) if crime == "fraud" else {}

    def get(key):
        if key in states and states[key]["display"] is not None:
            return states[key]["display"]
        choices = values.get(key)
        if not choices:
            return UNKNOWN
        label = choices[0][1]
        return UNKNOWN if any(marker in label for marker in UNCERTAINTY_MARKERS) else label

    def chosen(key):
        options = values.get(key)
        return options[0][0] + 1 if options else 0

    transfer = (FRAUD_TRANSFERS[chosen("q3")] or UNKNOWN) if crime == "fraud" else ""
    if crime == "fraud" and states["q3"]["state"] != "answered":
        transfer = get("q3")
    title, description = overview(crime, get, chosen)
    if crime == "fraud" and pages.get("1", {}).get("__form_version", {}).get("value") == "2":
        role = pages.get("1", {}).get("case_role", {}).get("value")
        if role != "1":
            title = "제한 경로의 사건 기록"
            description = "작성자의 입장에 따라 사건 기록만 정리했습니다. 전달액·피해 회복·피고인 역할은 추정하지 않습니다."
    cards = [("사건 유형", f"{CRIME_TYPES[crime][0]} 관련", "scales")]
    for label, key, icon in CARD_FIELDS[crime]:
        value = get(key)
        if crime == "fraud" and key == "q1":
            value = FRAUD_DEALS[chosen(key)] if chosen(key) else NOT_PROVIDED
        if crime == "fraud" and key == "q3":
            value = transfer
        cards.append((label, value, icon))

    timeline = [(label, " · ".join(get(key) for key in keys)) for label, keys in TIMELINE_FIELDS[crime]]
    if crime == "fraud":
        timeline[1] = ("전달 여부", transfer)
    review = {"확인되지 않은 항목": [], "다툼이 있다고 답한 항목": []}
    for key, label in (REVIEW_FIELDS[crime].items() if crime != "fraud" else ()):
        choices = values.get(key)
        if choices and "다툼" in choices[0][1]:
            review["다툼이 있다고 답한 항목"].append(label)
        elif choices and get(key) == UNKNOWN:
            review["확인되지 않은 항목"].append(label)

    evidence = values.get("q7", [])
    if crime == "fraud":
        review = {"모르거나 기억나지 않는다고 답한 항목": [], "입력하지 않은 항목": []}
        for item in states.values():
            if item["state"] == "unknown":
                review["모르거나 기억나지 않는다고 답한 항목"].append(item["label"])
            elif item["state"] == "unanswered":
                review["입력하지 않은 항목"].append(item["label"])
        evidence_state = states["q7"]["state"]
        evidence_message = {
            "none": "보유하거나 파악한 자료가 없다고 답했습니다. 사건 전체에 증거가 없다는 뜻은 아닙니다.",
            "unknown": "자료 보유 여부를 모른다고 답했습니다.",
            "legacy_none_or_unknown": "기존 ‘없음·모름’ 통합 응답입니다. 자료가 없는지, 보유 여부를 모르는지는 구분할 수 없습니다.",
            "unanswered": "보유 자료에 대한 답변을 입력하지 않았습니다.",
        }.get(evidence_state)
        return dict(title=title, description=description, cards=cards, timeline=timeline,
                    review=review, evidence=evidence if evidence_state == "answered" else [],
                    sections=sections, answer_states=states, evidence_message=evidence_message)
    if evidence and evidence[0][1] == "없음·모름":
        evidence = []
    return dict(title=title, description=description, cards=cards, timeline=timeline,
                review=review, evidence=evidence, sections=sections)

