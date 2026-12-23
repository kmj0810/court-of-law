"""Fraud-only legal/preparation rules; no report, database, or rendering dependency."""
from consultation_common import AdviceList
from consultation_sources import references


def analyze_fraud_answers(case):
    """Analyze only validated user-reported answers, never a display report."""
    if case.crime != "fraud":
        raise ValueError("사기 사건 답변이 필요합니다.")
    states = case.states
    value = case.value

    issues, preparation, questions, cautions = (AdviceList() for _ in range(4))
    issues.add("explanation_link", "거래 당시 어떤 설명을 듣고 어떤 이유로 거래를 결정했는지 확인할 필요가 있습니다. 약속이 있었다는 것만으로 거짓 설명이었다고 판단하지 않습니다.",
               inputs=("q3", "q6"), sources=("criminal_347", "supreme_2012do14516"), kind="legal")
    questions.add("core", "제 답변에서 사기 관련 검토를 위해 더 확인해야 할 사실은 무엇인가요?", inputs=("q1", "q3", "q6", "q8"))
    preparation.add("timing", "거래·설명·전달·이행의 시점을 아는 범위에서 구분해 준비해 주세요. 대략적인 기간을 정확한 날짜로 바꾸지 않습니다.", inputs=("q5", "attempt_when"))
    deal = value("q1")
    deal_rules = {
        "1": ("loan", "돈을 빌릴 당시의 설명과 이후 상환 경위를 구분해 주세요. 미상환만으로 처음부터 갚을 의사나 능력이 없었다고 단정할 수 없습니다.", "차용 당시 설명과 이후 미상환을 구별하려면 어떤 자료가 필요한가요?"),
        "2": ("goods", "물품에 관한 설명과 실제 제공 약속의 내용·범위를 확인해 주세요. 현재 설문으로 실제 보유 상태는 확인되지 않습니다.", "물품 설명과 실제 제공 약속의 차이를 어떤 자료로 정리하면 좋을까요?"),
        "3": ("investment", "수익에 관한 설명·보장 조건과 위험 안내가 무엇이었는지 확인해 주세요. 투자 손실이나 미이행만으로 거짓 설명을 확정하지 않습니다.", "수익 설명과 위험 안내 중 어떤 부분을 확인해서 준비해야 하나요?"),
        "4": ("service", "서비스의 제공 범위·완료 기준과 실제 이행했다고 보는 부분을 구분해 준비해 주세요.", "계약한 서비스 범위와 이행 여부를 어떻게 비교하면 좋을까요?"),
        "5": ("other_deal", "기타 거래로 답했습니다. 입력한 설명은 사용자 진술로만 보관하며 특정 거래 유형으로 다시 분류하지 않습니다.", "제가 적은 거래에서 먼저 확인할 약속과 이행 범위는 무엇인가요?"),
    }
    if deal in deal_rules:
        key, text, question = deal_rules[deal]
        sources = ("criminal_347", "supreme_2012do14516") if deal == "1" else ("criminal_347",)
        issues.add(key, text, inputs=("q1", "q6", "q8"), sources=sources, kind="legal" if deal == "1" else "preparation")
        questions.add(key, question, inputs=("q1",))
    transfer = value("q3")
    if transfer in ("1", "2", "3"):
        preparation.add("transfer", "건넸다고 답한 돈·물건의 대상, 방법, 금액·가치와 상대방 설명의 연결을 확인해 주세요. 수령 여부는 별도 확인 사항입니다.", inputs=("q3", "q4"))
    elif transfer == "4":
        issues.add("no_transfer", "돈·물건을 건네지 않았다고 답했습니다. 이 답변만으로 법적 검토가 끝나는 것은 아니며, 미수 관련 검토가 필요한지는 별도 상담 사항입니다.", inputs=("q3",), sources=("criminal_347", "criminal_352"), kind="legal")
        questions.add("no_transfer", "돈·물건을 건네지 않은 상황에서도 미수 등 검토할 법적 문제가 있나요?", inputs=("q3",), sources=("criminal_352",))
    promise = value("q6")
    if promise == "5":
        issues.add("no_promise", "구체적인 약속이 없었다고 답했습니다. 다른 설명이나 행동이 거래 결정에 영향을 주었는지 확인할 사항입니다.", inputs=("q6",), sources=("criminal_347",), kind="legal")
    elif promise in ("1", "2", "3", "4"):
        promise_preparation = {
            "1": "정해진 날짜에 갚겠다는 설명을 들었다고 답했습니다. 약속한 날짜와 조건을 확인해 주세요. 날짜가 지났다고 자동 판단하지 않습니다.",
            "2": "물건·서비스를 제공하겠다는 설명을 들었다고 답했습니다. 구체적인 제공 대상·범위·예정 시점을 확인해 주세요.",
            "3": "수익을 보장한다는 설명을 들었다고 답했습니다. 보장한 내용·조건과 위험 설명을 확인해 주세요. 실제 수익이나 손실은 확인되지 않았습니다.",
            "4": "기타 약속으로 답했습니다. 적은 내용은 사용자 진술로 보관하고 약속의 구체적인 의미·조건을 상담에서 확인해 주세요.",
        }
        preparation.add("promise", promise_preparation[promise], inputs=("q6",))
    performance = value("q8")
    if promise == "5" and performance in ("1", "2", "3", "4"):
        cautions.add("promise_scope", "구체적인 약속 없음과 이행 상태를 함께 답했습니다. 반드시 모순은 아니지만, 어떤 설명·행동을 기준으로 이행 상태를 답했는지 확인이 필요합니다.", inputs=("q6", "q8"))
    else:
        rules = {
            "1": ("not_performed", "전혀 이행되지 않았다고 답했습니다. 거래 당시 설명과 이후 미이행 사정을 나누어 확인해 주세요.", "미이행 경위와 거래 당시 설명을 구별하려면 무엇을 확인해야 하나요?"),
            "2": ("partial", "일부 이행되었다고 답했습니다. 약속한 범위와 이행한 범위·시점을 비교해 준비해 주세요. 일부 이행만으로 법적 결론을 내리지 않습니다.", "일부 이행한 범위와 시점은 검토에 어떤 영향을 주나요?"),
            "3": ("completed", "전부 이행되었다고 답했습니다. 그럼에도 문제 삼는 설명이나 거래 내용이 무엇인지 확인해 주세요.", "전부 이행되었다는 답변과 제가 문제 삼는 내용은 어떻게 구분해 상담해야 하나요?"),
            "4": ("before_due", "아직 이행 기한 전이라고 답했습니다. 기한 위반으로 표현하지 않고, 약속한 기한과 현재 문제 삼는 설명을 구분해 주세요.", "기한이 지나기 전인 현재 어떤 사실을 확인해 두면 좋을까요?"),
        }
        if performance in rules:
            key, text, question = rules[performance]
            preparation.add(key, text, inputs=("q8",))
            questions.add(key, question, inputs=("q8",))
    evidence = []
    evidence_preparation = {
        "1": "송금 내역에서 송금인·수취인·금액·시점 및 해당 거래와의 연결을 확인해 주세요.",
        "2": "메시지·채팅은 거래 전후 전체 대화에서 설명·약속·변경 내용과 대화 당사자·시점을 확인해 주세요.",
        "3": "차용증·계약서는 당사자·제공 범위·기한·변경 사항을 확인해 주세요.",
        "4": "통화 녹음은 원본 보관 여부와 대화 당사자·시점·해당 거래와의 연결을 확인해 주세요.",
        "5": "목격자·기타 자료에 관해 적은 내용과 실제로 확인할 수 있는 범위를 구분해 준비해 주세요.",
    }
    for material in case.materials:
        key = material["choice_id"]
        evidence.append(dict(material, input_ids=list(material["input_ids"])))
        preparation.add("evidence_" + key, evidence_preparation.get(key, "보유한다고 답한 자료의 종류와 사건 관련성을 별도로 확인해 주세요."), inputs=("q7",))
    evidence_state = states["q7"]["state"]
    if evidence:
        questions.add("evidence", "보유했다고 답한 자료로 무엇을 확인할 수 있고, 무엇이 더 필요한가요?", inputs=("q7",))
    else:
        evidence_followups = {
            "none": "자료가 없다고 답했습니다. 상담 준비를 위해 확보 가능한 자료가 있는지 확인해 주세요.",
            "unknown": "보유 여부를 모른다고 답했습니다. 기기·계정 등에 관련 자료가 보관되어 있는지 먼저 확인해 주세요.",
            "legacy_none_or_unknown": "과거 통합 응답은 자료 없음과 보유 여부 모름을 구분할 수 없습니다. 필요하면 기존 답변을 수정해 주세요.",
            "unanswered": "자료 보유에 대한 답변을 입력하지 않았습니다. 자료 없음으로 해석하지 않습니다.",
        }
        preparation.add("evidence_state", evidence_followups[evidence_state], inputs=("q7",))
        questions.add("evidence", "상담 전에 우선 확인하거나 확보할 자료는 무엇인가요?", inputs=("q7",))
    if transfer == "4" and "1" in (value("q7") or []):
        cautions.add("transfer_scope", "미전달과 송금 내역 보유를 함께 답했습니다. 송금 내역이 이번 거래에 해당하는지 확인이 필요하며, 실제 전달로 바꾸어 해석하지 않습니다.", inputs=("q3", "q7"))
    amount = value("amount") or value("value")
    if value("q4") in ("1", "2", "3", "4") and amount:
        bucket = 1 if int(amount) < 1000000 else 2 if int(amount) < 5000000 else 3 if int(amount) < 10000000 else 4
        if str(bucket) != value("q4"):
            cautions.add("amount_range", "금액·가치 구간과 구체 입력이 맞지 않습니다. 어느 답변이 맞는지 정하지 않고 확인할 항목으로 남깁니다.", inputs=("q4", "amount", "value"))
    for key, state in states.items():
        if key == "q7":
            continue
        if state["state"] in ("unknown", "unanswered"):
            text = "모르거나 기억나지 않는다고 답했습니다" if state["state"] == "unknown" else "입력하지 않았습니다"
            preparation.add("missing_" + key, f"{state['label']}: {text}. 필요한 경우 상담 전에 확인해 주세요.", inputs=(key,))
    if value("q9"):
        preparation.add("statement", "추가 진술에는 의심 이유와 반대 정황이 함께 포함될 수 있습니다. 원문을 상담에서 확인하며 법적 결론으로 자동 해석하지 않습니다.", inputs=("q9",))
    used = {"criminal_1", "criminal_347"}
    for group in (issues, preparation, questions, cautions):
        for item in group.result():
            used.update(item["source_ids"])
    return {
        "crime": "fraud", "rules_version": "2026-11-19.1",
        "notice": "사용자 답변을 정리한 상담 준비 자료입니다. 사건 사실·자료 진위는 확인되지 않았으며 법적 책임이나 결과를 판단하지 않습니다.",
        "issues": issues.result(),
        "reported_materials": {"state": evidence_state, "items": evidence, 
                               "note": "보유 응답과 내용·진위·증명력은 별개입니다. 선택하지 않은 자료를 없다고 판단하지 않으며 여러 자료가 일치한다고 가정하지 않습니다."},
        "preparation": preparation.result(), "lawyer_questions": questions.result(),
        "answer_states": states, "answer_checks": cautions.result(),
        "preparation_notice": "준비 자료는 상담을 위한 추천이며 법률상 필수 증거 목록이 아닙니다.",
        "law_applicability": {"status": "needs_review", "source_ids": ["criminal_1"],
                              "message": "사건 발생일과 적용 법령 확인이 필요합니다. 설문 시점은 대략적이므로 현재 법령 버전을 사건에 자동 적용하지 않습니다."},
        "legal_sources": references(used),
    }
