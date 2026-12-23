"""Validated, active user-reported answers, independent of reports and legal rules."""
from copy import deepcopy
from dataclasses import dataclass

from questionnaire import fields_for
from answer_schema import FRAUD_MATERIAL_STATES, FRAUD_UNKNOWN_CHOICES
from answer_validation import choice_error, text_error, valid_note

NOT_PROVIDED = "입력하지 않음"


def load_active_pages(crime, pages):
    """Validate saved answer shapes and discard inactive fields without rewriting input."""
    if not isinstance(pages, dict):
        raise ValueError("페이지별 답변이 필요합니다.")
    raw = {}
    for page in ("1", "2", "3"):
        saved = pages.get(page, {})
        if not isinstance(saved, dict):
            raise ValueError("페이지 답변 형식이 올바르지 않습니다.")
        raw.update(saved)
    result = {}
    for page in range(1, 4):
        result[str(page)] = {}
        for field in fields_for(crime, page, raw):
            answer = raw.get(field.key)
            if answer is None:
                continue
            if not isinstance(answer, dict):
                raise ValueError(f"{field.key}: 답변 형식을 확인해 주세요.")
            value = answer.get("value")
            if value is None or value == [] or value == "":
                continue
            if field.options:
                values = value if field.multiple else [value]
                if not values or choice_error(field, values, stored=True):
                    raise ValueError(f"{field.key}: 선택한 답변을 확인해 주세요.")
            elif text_error(field, value):
                raise ValueError(f"{field.key}: 입력값을 확인해 주세요.")
            elif not value.strip():
                continue
            note = answer.get("other")
            if note is not None and not valid_note(note):
                raise ValueError(f"{field.key}: 기타 입력 형식을 확인해 주세요.")
            result[str(page)][field.key] = deepcopy(answer)
            if not field.allow_other:
                result[str(page)][field.key].pop("other", None)
    if crime == "fraud" and raw.get("__form_version", {}).get("value") == "2":
        result["1"]["__form_version"] = {"value": "2"}
    if crime == "theft" and raw.get("__theft_version", {}).get("value") == "2":
        result["1"]["__theft_version"] = {"value": "2"}
    if crime == "assault" and raw.get("__assault_version", {}).get("value") == "2":
        result["1"]["__assault_version"] = {"value": "2"}
    if crime == "injury" and raw.get("__injury_version", {}).get("value") == "2":
        result["1"]["__injury_version"] = {"value": "2"}
    if crime == "intimidation" and raw.get("__intimidation_version", {}).get("value") == "2":
        result["1"]["__intimidation_version"] = {"value": "2"}
    if crime == "defamation" and raw.get("__defamation_version", {}).get("value") == "2":
        result["1"]["__defamation_version"] = {"value":"2"}
    return result



def fraud_answer_states(pages):
    answers = {key: answer for page in pages.values() for key, answer in page.items()}
    states = {}
    for page in range(1, 4):
        for field in fields_for("fraud", page, answers):
            value = answers.get(field.key, {}).get("value")
            if value is None or value == [] or (isinstance(value, str) and not value.strip()):
                state, display = "unanswered", NOT_PROVIDED
            elif field.key == "q7" and value == ["7"]:
                state, display = FRAUD_MATERIAL_STATES["7"], "자료 없음"
            elif field.key == "q7" and value == ["8"]:
                state, display = FRAUD_MATERIAL_STATES["8"], "보유 여부 모름"
            elif field.key == "q7" and "6" in (value if isinstance(value, list) else [value]):
                state, display = FRAUD_MATERIAL_STATES["6"], "없음·모름 (통합 응답으로 구분 불가)"
            elif field.unknown_choices and (value in field.unknown_choices if isinstance(value, str)
                                         else any(v in field.unknown_choices for v in value)):
                state, display = "unknown", (dict(field.choice_items).get(value) if isinstance(value, str) else "모름")
            elif field.key in FRAUD_UNKNOWN_CHOICES and value == FRAUD_UNKNOWN_CHOICES[field.key]:
                state, display = "unknown", field.options[int(value) - 1]
            else:
                state, display = "answered", None
            states[field.key] = {"state": state, "display": display, "label": field.label}
    if answers.get("__form_version", {}).get("value") == "2":
        for key, label in (("q3", "전달 여부"), ("q8", "약속 이행 여부")):
            states.setdefault(key, {"state": "uncollected", "display": "제한 경로에서 수집하지 않음", "label": label})
    return states


@dataclass
class CaseAnswers:
    """A detached snapshot; possession and user statements are never verified facts."""
    crime: str
    pages: dict
    answers: dict
    states: dict
    materials: list
    source: str = "user_reported"
    schema_version: int = 1
    comparison_context: dict | None = None

    def value(self, key):
        return self.answers.get(key, {}).get("value")


def load_case_answers(crime, pages):
    active = load_active_pages(crime, pages)
    answers = {key: answer for page in active.values() for key, answer in page.items()}
    states = fraud_answer_states(active) if crime == "fraud" else {}
    materials = []
    evidence_key = "t_q7" if crime == "theft" and answers.get("__theft_version", {}).get("value") == "2" else "q7"
    if crime == "assault" and answers.get("__assault_version", {}).get("value") == "2":
        evidence_key = "a_q7"
    if crime == "injury" and answers.get("__injury_version", {}).get("value") == "2":
        evidence_key = "i_q7"
    if crime == "intimidation" and answers.get("__intimidation_version", {}).get("value") == "2":
        evidence_key = "h_q7"
    if crime == "defamation" and answers.get("__defamation_version", {}).get("value") == "2":
        evidence_key = "d_q7"
    evidence_field = next(f for f in fields_for(crime, 3, answers) if f.key == evidence_key)
    for choice_id in answers.get(evidence_key, {}).get("value", []):
        if choice_id in evidence_field.exclusive_choices:
            continue
        note = answers[evidence_key].get("other") if choice_id in evidence_field.other_choices else None
        materials.append({"choice_id": choice_id, "label": dict(evidence_field.choice_items)[choice_id],
                          "user_note": note, "status": "reported_possession", "verified": False,
                          "input_ids": [evidence_key]})
    case = CaseAnswers(crime, active, answers, states, materials)
    if crime == "theft" and answers.get("__theft_version", {}).get("value") == "2":
        from theft_questionnaire import states_for
        case.states = states_for(active)
        case.schema_version = 2
    if crime == "assault" and answers.get("__assault_version", {}).get("value") == "2":
        from assault_questionnaire import states_for as assault_states
        case.states = assault_states(active)
        case.schema_version = 2
    if crime == "injury" and answers.get("__injury_version", {}).get("value") == "2":
        from injury_questionnaire import states_for as injury_states
        case.states = injury_states(active)
        case.schema_version = 2
    if crime == "intimidation" and answers.get("__intimidation_version", {}).get("value") == "2":
        from intimidation_questionnaire import states_for as intimidation_states
        case.states = intimidation_states(active)
        case.schema_version = 2
    if crime == "fraud" and answers.get("__form_version", {}).get("value") == "2":
        case.schema_version = 2
        from fraud_questionnaire import context_for
        case.comparison_context = context_for(case)
    if crime == "defamation" and answers.get("__defamation_version", {}).get("value") == "2":
        from defamation_questionnaire import states_for as defamation_states
        case.states = defamation_states(active)
        case.schema_version = 2
    return case
