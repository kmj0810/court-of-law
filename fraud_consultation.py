"""Compose existing consultation presentation from independent answer analysis."""
from case_answers import load_case_answers
from case_report import build_report
from fraud_analysis import analyze_fraud_answers


def build_fraud_consultation(pages, *, report=None):
    """Compose presentation; a route may reuse its report for these same pages."""
    case = load_case_answers("fraud", pages)
    if report is None:
        report = build_report("fraud", case.pages)
    result = analyze_fraud_answers(case)
    result["summary"] = {
        "title": report["title"], "description": report["description"],
        "cards": report["cards"], "timeline": report["timeline"],
        "answers": report["sections"], "additional_statement": case.value("q9"),
        "status": "user_reported", "verified_case_facts": [],
    }
    result["reported_materials"]["message"] = report["evidence_message"]
    return result
