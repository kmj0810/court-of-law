"""Build questionnaire pages and validate their answers."""

from dataclasses import dataclass, replace

from questionnaire_content import QUESTIONNAIRES
from answer_schema import (FRAUD_LEGACY_MATERIAL, FRAUD_MATERIAL_STATES,
                           check_fraud_choices)
from answer_validation import NUMBER, choice_error, text_error, valid_note

TEXT_LIMIT = 1000


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    options: tuple = ()
    multiple: bool = False
    numeric: bool = False
    limit: int = TEXT_LIMIT
    condition: tuple = ()
    standalone_choices: tuple = ()
    legacy_choices: tuple = ()
    allow_legacy: bool = False
    allow_other: bool = True
    conditions: tuple = ()
    required: bool | None = None
    optional: bool = False
    input_type: str = "text"
    minimum: int | None = None
    option_ids: tuple = ()
    allowed_legacy: tuple | None = None
    unknown_choices: tuple = ()

    @property
    def choice_ids(self):
        return self.option_ids or tuple(str(i) for i in range(1, len(self.options) + 1))

    @property
    def choice_items(self):
        return tuple(zip(self.choice_ids, self.options))

    @property
    def is_required(self):
        return bool(self.options) if self.required is None else self.required

    @property
    def other_choices(self):
        return [key for key, option in self.choice_items if self.allow_other and "기타" in option]

    @property
    def exclusive_choice(self):
        return self.choice_ids[-1] if self.multiple else ""

    @property
    def exclusive_choices(self):
        return self.standalone_choices or ((self.exclusive_choice,) if self.multiple else ())

    @property
    def names(self):
        return (self.key, self.key + "_other") if self.other_choices else (self.key,)


def picked(answers, key, *options):
    return answers.get(key, {}).get("value") in options


def detail(key, label, *, numeric=False, condition=()):
    return Field(key, label, numeric=numeric, limit=15 if numeric else 240, condition=condition)


def second_page(crime, answers, base):
    """Return three questions, each with any applicable follow-up fields."""
    q4, q5, q6 = ([field] for field in base)
    if crime == "fraud":
        if picked(answers, "q3", "4"):
            q4 = [detail("attempt", "실제로 건넨 것이 없다면 어떤 거래를 시도했나요?")]
            q5 = [Field("attempt_when", "약속이나 거래 시도는 언제 있었나요?", base[1].options)]
        else:
            money = picked(answers, "q3", "1", "3")
            goods = picked(answers, "q3", "2", "3")
            if picked(answers, "q3", "5"):
                money = picked(answers, "q1", "1", "3", "4")
                goods = picked(answers, "q1", "2")
            if money:
                q4.append(detail("amount", "정확한 금액 (원)", numeric=True))
                q5.append(detail("payment", "송금 또는 결제 방법"))
            if goods:
                q4.extend([
                    detail("goods", "물건의 종류"),
                    detail("quantity", "물건의 수량", numeric=True),
                    detail("value", "물건의 정확한 가치 (원)", numeric=True),
                ])
            q5.append(detail("frequency", "거래 횟수", numeric=True))
            if not (money or goods):
                q4.append(detail("amount", "정확한 금액 또는 가치 (원)", numeric=True))
    elif crime == "theft":
        q4.extend([
            detail("quantity", "정확한 수량", numeric=True),
            detail("value", "정확한 금액 (원)", numeric=True),
        ])
        q5.append(detail("when", "사건 시점"))
        if picked(answers, "q3", "2"):
            q6.extend([detail("permission", "어디까지 허락받았나요?"),
                       detail("return_promise", "반환에 대해 어떤 약속이 있었나요?")])
        if picked(answers, "q2", "3", "5"):
            q6.append(detail("possession", "당시 실제로 누가 물건을 가지고 있거나 관리했나요?"))
    elif crime == "assault":
        q5.append(detail("when", "사건 시점"))
        if picked(answers, "q3", "2", "3"):
            q5.append(detail("order", "누가 먼저 어떤 행동을 했고 그다음에는 무슨 일이 있었나요?"))
        q6.append(detail("diagnosis", "부상이나 진단 내용을 아는 범위에서 적어 주세요.", condition=("q6", "2", "3")))
    elif crime == "injury":
        q4.append(detail("treatment", "입원·수술 후 치료는 얼마나 이어졌나요?", condition=("q4", "4")))
        q6.append(detail("when", "부상이 발생한 시점"))
        if picked(answers, "q2", "5"):
            q6.append(detail("other_cause", "다른 사고나 기존 부상 가능성이 있었나요?"))
    elif crime == "intimidation":
        q5.append(detail("when", "위협이 있었던 시점"))
        if picked(answers, "q2", "3"):
            q6.extend([detail("message", "문자·SNS에서 실제로 사용된 표현"),
                       detail("sent_at", "해당 메시지의 전송 시점")])
        if picked(answers, "q2", "4"):
            q6.append(detail("gesture", "어떤 행동이나 몸짓이 있었나요?"))
    elif crime == "defamation":
        q5.append(detail("when", "발언이나 게시가 시작된 시점"))
        if picked(answers, "q2", "1"):
            q4.append(detail("visibility", "게시물이 공개된 범위"))
            q5.append(detail("duration", "게시 기간"))
        if picked(answers, "q2", "3"):
            q4.extend([detail("listeners", "현장에서 누가 들었나요?"),
                       detail("relayed", "다른 사람에게 전달됐거나 전달될 가능성이 있었나요?")])
        if picked(answers, "q1", "4"):
            q6.append(detail("factual_claim", "의견이나 욕설 외에 구체적인 사건이나 행동을 주장한 표현이 있었나요?"))
    return q4, q5, q6


def groups_for(crime, page, answers, *, include_conditional=False):
    if crime == "defamation" and answers.get("__defamation_version", {}).get("value") == "2":
        from defamation_questionnaire import groups_for as defamation_groups
        return defamation_groups(page, answers, include_conditional=include_conditional)
    if crime == "intimidation" and answers.get("__intimidation_version", {}).get("value") == "2":
        from intimidation_questionnaire import groups_for as intimidation_groups
        return intimidation_groups(page, answers, include_conditional=include_conditional)
    if crime == "injury" and answers.get("__injury_version", {}).get("value") == "2":
        from injury_questionnaire import groups_for as injury_groups
        return injury_groups(page, answers, include_conditional=include_conditional)
    if crime == "assault" and answers.get("__assault_version", {}).get("value") == "2":
        from assault_questionnaire import groups_for as assault_groups
        return assault_groups(page, answers, include_conditional=include_conditional)
    if crime == "theft" and answers.get("__theft_version", {}).get("value") == "2":
        from theft_questionnaire import groups_for as theft_groups
        return theft_groups(page, answers, include_conditional=include_conditional)
    if crime == "fraud" and answers.get("__form_version", {}).get("value") == "2":
        from fraud_questionnaire import groups_for as fraud_groups
        return fraud_groups(page, answers, include_conditional=include_conditional)
    _, questions = QUESTIONNAIRES[crime][page - 1]
    first = (page - 1) * 3 + 1
    fields = [Field(f"q{n}", label, options, multiple=n == 7)
              for n, (label, options) in enumerate(questions, first)]
    if crime == "fraud":
        for field in fields:
            check_fraud_choices(field.key, field.options)
    if crime == "fraud" and page == 3:
        fields[0] = replace(fields[0], standalone_choices=tuple(FRAUD_MATERIAL_STATES),
                            legacy_choices=(FRAUD_LEGACY_MATERIAL,),
                            allow_legacy=answers.get("q7", {}).get("value") == [FRAUD_LEGACY_MATERIAL])
    if page == 2:
        groups = second_page(crime, answers, fields)
        return [[field for field in group if include_conditional or is_active(field, answers)]
                for group in groups]
    return [[field] for field in fields]


def is_active(field, answers):
    conditions = field.conditions + ((field.condition,) if field.condition else ())
    for clause in conditions:
        value = answers.get(clause[0], {}).get("value")
        values = value if isinstance(value, list) else [value]
        if not any(value in clause[1:] for value in values):
            return False
    return True


def fields_for(crime, page, answers):
    return [field for group in groups_for(crime, page, answers) for field in group]


def validate(fields, form, *, partial=False):
    answers, errors = {}, {}
    for field in fields:
        values = form.getlist(field.key)
        if field.options:
            error = choice_error(field, values)
            if error == "choice":
                errors[field.key] = "목록에 있는 항목만 선택해 주세요."
                continue
            if error == "exclusive":
                if not field.allow_other:
                    errors[field.key] = "단독 선택 항목은 다른 항목과 함께 선택할 수 없습니다."
                elif field.legacy_choices:
                    errors[field.key] = "자료 없음·보유 여부 모름·기존 통합 응답은 각각 단독으로 선택해 주세요."
                else:
                    errors[field.key] = "없음·모름은 다른 자료와 함께 선택할 수 없습니다."
            if not values:
                if field.is_required and not partial:
                    errors[field.key] = "항목을 선택해 주세요."
                continue
            answer = {"value": values if field.multiple else values[0]}
            if set(values).intersection(field.other_choices):
                other = form.getlist(field.key + "_other")
                note = other[0].strip() if len(other) == 1 else ""
                if len(other) > 1 or not valid_note(note) or (not note and not partial):
                    errors[field.key] = "기타 내용을 240자 이내로 적어 주세요."
                if note:
                    answer["other"] = note[:240]
        else:
            value = values[0].strip() if len(values) == 1 else ""
            error = text_error(field, value)
            if len(values) > 1 or error == "length":
                errors[field.key] = f"{field.limit}자 이내로 작성해 주세요."
            elif error == "number":
                errors[field.key] = "숫자만 입력해 주세요."
            elif error == "minimum":
                errors[field.key] = f"{field.minimum} 이상의 숫자를 입력해 주세요."
            elif error == "date":
                errors[field.key] = "올바른 날짜 또는 연·월을 입력해 주세요."
            if not value:
                if field.is_required and not partial:
                    errors[field.key] = "값을 입력해 주세요."
                continue
            answer = {"value": value[:field.limit]}
        answers[field.key] = answer
    return answers, errors


def complete(fields, answers):
    for field in fields:
        if not field.is_required:
            continue
        answer = answers.get(field.key)
        if not answer:
            return False
        if not field.options:
            if not answer.get("value"):
                return False
            continue
        values = answer["value"] if field.multiple else [answer["value"]]
        if set(values).intersection(field.other_choices) and not answer.get("other"):
            return False
    return True
