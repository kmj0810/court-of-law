"""Version-two fraud form, with stable historical IDs and no prose inputs."""
from copy import deepcopy

from questionnaire import Field, is_active
from answer_schema import FRAUD_OPTIONS

VERSION_KEY = "__form_version"
VERSION = "2"
HISTORY_KEY = "__legacy"
HEADINGS = ("어떤 거래였고, 무엇이 문제인가요?", "규모·시점·현재 상태를 알려 주세요", "자료와 피해 회복 상황을 정리해 주세요")
DIRECT = (("case_role", "1"),)
TRANSFERRED = DIRECT + (("q3", "1", "2", "3", "5"),)
CONCERNS = {
    "1": ("갚을 수 있는 사정에 관한 설명", "빌린 돈을 사용할 목적에 관한 설명", "담보·보증에 관한 설명", "갚겠다는 약속이 지켜지지 않은 점"),
    "2": ("물건을 가지고 있다는 설명", "물건을 구하거나 발송한다는 설명", "물건의 종류·상태에 관한 설명", "물건 제공 약속이 지켜지지 않은 점"),
    "3": ("수익·원금 보장 설명", "투자 위험에 관한 설명", "투자금 사용처에 관한 설명", "손실이나 약속 미이행"),
    "4": ("제공할 업무·결과물 범위", "완료 시점에 관한 설명", "업무 수행 능력·자격에 관한 설명", "업무 제공 약속 미이행"),
}


def version_two(answers):
    return answers.get(VERSION_KEY, {}).get("value") == VERSION


def choice(key, label, options, *, condition=(), optional=False, multiple=False,
           exclusive=(), legacy=(), answers=None, ids=(), unknown=()):
    old = (answers or {}).get(key, {}).get("value", [])
    old = old if isinstance(old, list) else [old]
    return Field(key, label, tuple(options), multiple=multiple, allow_other=False,
                 conditions=tuple(condition), required=not optional, optional=optional,
                 standalone_choices=tuple(exclusive), legacy_choices=tuple(legacy),
                 allowed_legacy=tuple(v for v in old if v in legacy),
                 option_ids=tuple(ids), unknown_choices=tuple(unknown))


def number(key, label, condition, *, minimum=0):
    return Field(key, label, numeric=True, limit=15, required=True,
                 allow_other=False, conditions=tuple(condition), minimum=minimum)


def groups_for(page, answers, *, include_conditional=False):
    def c(key, label, options, **kwargs):
        return choice(key, label, options, answers=answers, **kwargs)
    if page == 1:
        fields = [
            c("case_role", "이번 사기 관련 사건에서 어떤 입장이신가요?",
              ("돈이나 물건을 건네는 쪽의 거래 당사자", "돈이나 물건을 받는 쪽의 거래 당사자", "다른 당사자를 대신해 작성", "거래에 직접 참여하지 않은 사람", "어떤 입장인지 구분하기 어려움"), unknown=("5",)),
            c("q1", "어떤 거래나 약속이 있었나요?", FRAUD_OPTIONS["q1"] + ("위 선택지에 해당하는 거래 없음", "거래 유형을 모름"), legacy=("5",), unknown=("7",)),
            c("q3", "실제로 돈이나 물건을 건넸나요?", FRAUD_OPTIONS["q3"], condition=DIRECT, unknown=("5",)),
            c("q6", "상대방은 어떤 약속이나 설명을 했나요?", FRAUD_OPTIONS["q6"] + ("어떤 설명이었는지 모름·기억나지 않음", "위 선택지에 해당하는 설명 없음"), legacy=("4",), unknown=("6",)),
        ]
        for deal, options in CONCERNS.items():
            fields.append(c("concern_" + deal, "상대방의 설명이나 행동에서 어떤 부분이 문제라고 생각하나요?",
                            options + ("문제 되는 부분을 특정하기 어려움", "문제 삼는 설명·행동 없음", "위 선택지에 해당하는 내용 없음"),
                            multiple=True, ids=("1", "2", "3", "4", "9", "10", "11"),
                            exclusive=("9", "10", "11"), condition=(("q1", deal),), unknown=("9",)))
        fields += [
            c("trade_channel", "물품은 어떤 경로로 거래했나요?", ("중고거래·온라인 판매 플랫폼", "온라인 커뮤니티·SNS·메신저", "오프라인 대면 거래", "온라인·오프라인이 함께 관련됨", "모름", "위 선택지에 해당하는 경로 없음"), condition=(("q1", "2"),), unknown=("5",)),
            c("q2", "상대방과 어떤 관계였나요?", FRAUD_OPTIONS["q2"] + ("관계를 알 수 없음",), optional=True, unknown=("6",)),
        ]
    elif page == 2:
        fields = [
            c("q4", "이번 거래에서 건넨 돈이나 물건의 가치는 어느 정도인가요?", FRAUD_OPTIONS["q4"], condition=TRANSFERRED, unknown=("5",)),
            c("amount_status", "건넨 금액을 정확히 알고 있나요?", ("금액을 알고 있음", "모름"), optional=True,
              condition=DIRECT + (("q3", "1", "3"),), unknown=("2",)),
            number("amount", "건넨 원금·대금 (원)", DIRECT + (("q3", "1", "3"), ("amount_status", "1"))),
            c("value_status", "건넨 물건의 가치를 알고 있나요?", ("가치를 알고 있음", "모름"), optional=True,
              condition=DIRECT + (("q3", "2", "3"),), unknown=("2",)),
            number("value", "건넨 물건의 가치 (원)", DIRECT + (("q3", "2", "3"), ("value_status", "1"))),
            c("event_time", "거래하거나 거래를 시도한 시점을 얼마나 정확하게 알고 있나요?", ("정확한 날짜를 앎", "연·월까지 앎", "대략적인 기간만 앎", "기억나지 않음", "시점을 모름"), unknown=("4", "5")),
            Field("event_date", "알고 있는 거래 또는 거래 시도 날짜", input_type="date", limit=10,
                  required=True, allow_other=False, conditions=(("event_time", "1"),)),
            Field("event_month", "알고 있는 거래 또는 거래 시도 연·월", input_type="month", limit=7,
                  required=True, allow_other=False, conditions=(("event_time", "2"),)),
        ]
        when_key = "attempt_when" if answers.get("q3", {}).get("value") == "4" else "q5"
        fields += [
            c(when_key, "거래 시도는 언제 있었나요?" if when_key == "attempt_when" else "거래는 언제 있었나요?",
              FRAUD_OPTIONS["q5"], condition=(("event_time", "3"),), unknown=("5",)),
            c("q8", "약속은 현재 어떻게 되었나요?", FRAUD_OPTIONS["q8"], condition=DIRECT, unknown=("5",)),
            c("victim_count", "이 사건의 피해자는 몇 명이라고 알고 있나요?", ("1명으로 알고 있음", "2명 이상이며 인원을 알고 있음", "다른 피해자가 있다고 들었지만 인원은 모름", "피해자 수를 모름"), condition=DIRECT, unknown=("3", "4")),
            number("victim_number", "알고 있는 총인원 (명)", DIRECT + (("victim_count", "2"),), minimum=2),
        ]
    else:
        fields = [
            c("q7", "보유한 자료는 무엇인가요?", FRAUD_OPTIONS["q7"] + ("목격자가 있다고 알고 있음", "위 목록에 없는 자료를 보유함"),
              multiple=True, exclusive=("6", "7", "8"), legacy=("5", "6"), unknown=("8",)),
            c("recovery", "돌려받은 돈·물건이나 공탁이 있나요?", ("돌려받은 것이 없고, 공탁도 없는 것으로 알고 있음", "일부 돌려받음 (공탁 없음)", "전부 돌려받음 (공탁 없음)", "실제로 받은 것은 없지만 공탁이 있었다고 알고 있음", "돌려받은 것과 공탁이 모두 있음", "회복 여부나 범위를 모름", "해당 없음 — 돈·물건을 건네지 않음"), condition=TRANSFERRED, unknown=("6",)),
            c("recovery_amount_status", "실제로 돌려받은 금액을 알고 있나요?", ("금액을 알고 있음", "모름"), optional=True,
              condition=DIRECT + (("q3", "1", "3"), ("recovery", "2", "3", "5")), unknown=("2",)),
            number("recovery_amount", "실제로 돌려받은 금액 (원)", DIRECT + (("q3", "1", "3"), ("recovery", "2", "3", "5"), ("recovery_amount_status", "1"))),
            c("deposit_status", "공탁액을 입력할까요?", ("금액을 알고 있음", "모름"), optional=True,
              condition=TRANSFERRED + (("recovery", "4", "5"),), unknown=("2",)),
            number("deposit_amount", "공탁액 (원) — 실제 수령액과 별도", TRANSFERRED + (("recovery", "4", "5"), ("deposit_status", "1"))),
            c("recovery_scope", "공탁 외에 실제로 돌려받은 범위는 어느 정도인가요?", ("일부", "전부", "범위를 모름"), condition=TRANSFERRED + (("recovery", "5"),), unknown=("3",)),
            c("settlement", "상대방과 피해 보상 등에 관해 합의했나요?", ("합의하지 않음", "합의 논의 중", "합의함", "합의 여부·범위를 모름", "해당 없음"), condition=DIRECT, unknown=("4",)),
            c("settlement_scope", "알고 있는 합의 범위는 어디까지인가요?", ("본인에 관한 합의만 알고 있음", "일부 피해자와 합의했다고 알고 있음", "전체 피해자와 합의했다고 알고 있음", "범위를 모름"), condition=DIRECT + (("settlement", "3"), ("victim_count", "2", "3")), unknown=("4",)),
            c("no_punishment", "처벌을 원하지 않는다는 뜻을 표시한 적이 있나요?", ("표시하지 않음", "상대방에게만 전달함", "수사기관·법원에 제출했다고 알고 있음", "표시했지만 이후 철회·변경했다고 알고 있음", "모름", "해당 없음"), condition=DIRECT, unknown=("5",)),
            c("prior_record", "상대방이 과거에 형사처벌을 받은 적이 있는지 알고 있나요?", ("처벌 전력이 없다고 알고 있음", "사기 관련 전력이 있다고 알고 있음", "사기 외 전력이 있다고 알고 있음", "사기와 다른 범죄 전력이 모두 있다고 알고 있음", "모름"), condition=DIRECT, unknown=("5",)),
            c("prior_kind", "알고 있는 처벌 종류 (선택)", ("벌금", "징역·금고의 집행유예", "실형", "종류 모름"), multiple=True, exclusive=("4",), optional=True,
              condition=DIRECT + (("prior_record", "2", "3", "4"),), unknown=("4",)),
        ]
    return [[field] for field in fields if include_conditional or is_active(field, answers)]


def merge_page(pages, page, current):
    """Archive the old form once; retain inactive data without using it as active input."""
    result = deepcopy(pages)
    first = result.setdefault("1", {})
    if not version_two(first):
        if pages:
            first[HISTORY_KEY] = {"value": deepcopy(pages)}
        first[VERSION_KEY] = {"value": VERSION}
    # Q6 and Q8 move between pages; the archived old form retains the original values.
    for other_page in ("1", "2", "3"):
        if other_page != str(page):
            for key in current:
                result.get(other_page, {}).pop(key, None)
    result.setdefault(str(page), {}).update(deepcopy(current))
    return result


def legacy_pages(pages):
    first = pages.get("1", {})
    if version_two(first):
        return first.get(HISTORY_KEY, {}).get("value", {})
    return pages


def context_for(case):
    """Prepare evidence-limited inputs; this does not perform matching or run a trial."""
    role, deal = case.value("case_role"), case.value("q1")
    supported = role == "1" and (deal == "1" or (deal == "2" and case.value("trade_channel") in ("1", "2")))
    return {"schema_version": 2, "source": "user_reported", "verified": False,
            "record_only": role != "1", "comparison_scope_supported": supported,
            "comparison_implemented": False, "trial_implemented": False,
            "core_inputs": {key: deepcopy(case.value(key)) for key in
                            ("case_role", "q1", "q3", "q6", "q8", "q7", "concern_" + str(deal))},
            "unverified_defendant_statements": [], "verified_evidence": []}
