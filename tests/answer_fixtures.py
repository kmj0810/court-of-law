"""Synthetic compatibility cases; no real account or case data."""
import itertools


def fraud_cases():
    evidence = (None, ["1"], ["1", "2"], ["3", "4", "5"], ["6"], ["7"], ["8"], ["5"])
    for deal, transfer, promise, performance, material in itertools.product(
            "12345", "12345", "12345", "12345", evidence):
        pages = {
            "1": {"q1": {"value": deal}, "q2": {"value": "2"}, "q3": {"value": transfer}},
            "2": {"q4": {"value": "1"}, "q5": {"value": "5"}, "q6": {"value": promise},
                  "amount": {"value": "0"}, "value": {"value": "42"},
                  "goods": {"value": "가상 물건"}, "quantity": {"value": "2"},
                  "payment": {"value": "가상 결제"}, "frequency": {"value": "1"},
                  "attempt": {"value": "가상 시도"}, "attempt_when": {"value": "5"}},
            "3": {"q8": {"value": performance}, "q9": {"value": "가상 진술 <안전성>"}},
        }
        if material is not None:
            pages["3"]["q7"] = {"value": material}
            if "5" in material:
                pages["3"]["q7"]["other"] = "가상 기타 자료"
        yield pages


def sample():
    return next(fraud_cases())


def other_cases():
    from crimes import CRIME_TYPES
    from questionnaire import fields_for
    for crime in CRIME_TYPES:
        if crime == "fraud":
            continue
        for choice in range(1, 6):
            pages = {}
            for page in range(1, 4):
                answers = {k: v for p in pages.values() for k, v in p.items()}
                current = {}
                for field in fields_for(crime, page, answers):
                    if field.options:
                        value = str(min(choice, len(field.options)))
                        current[field.key] = {"value": [value] if field.multiple else value}
                        if value in field.other_choices:
                            current[field.key]["other"] = "가상 상세"
                    else:
                        current[field.key] = {"value": "1" if field.numeric else "가상 상세"}
                pages[str(page)] = current
            yield crime, pages
