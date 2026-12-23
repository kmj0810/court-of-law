"""Value constraints shared by form submissions and saved-answer loading."""
import re
from datetime import date

NUMBER = re.compile(r"[0-9]{1,15}")


def choice_error(field, values, *, stored=False):
    if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
        return "choice"
    choices = set(field.choice_ids)
    if not stored:
        if field.allowed_legacy is not None:
            choices.difference_update(set(field.legacy_choices) - set(field.allowed_legacy))
        elif not field.allow_legacy:
            choices.difference_update(field.legacy_choices)
    if (not set(values) <= choices or len(set(values)) != len(values)
            or (not field.multiple and len(values) > 1)):
        return "choice"
    if len(values) > 1 and set(field.exclusive_choices).intersection(values):
        return "exclusive"
    return None


def text_error(field, value):
    if not isinstance(value, str) or len(value) > field.limit:
        return "length"
    if field.numeric and value and not NUMBER.fullmatch(value):
        return "number"
    if field.numeric and value and field.minimum is not None and int(value) < field.minimum:
        return "minimum"
    if field.input_type in ("date", "month") and value:
        pattern = r"[0-9]{4}-[0-9]{2}-[0-9]{2}" if field.input_type == "date" else r"[0-9]{4}-[0-9]{2}"
        if not re.fullmatch(pattern, value):
            return "date"
        try:
            date.fromisoformat(value if field.input_type == "date" else value + "-01")
        except ValueError:
            return "date"
    return None


def valid_note(note):
    return isinstance(note, str) and len(note) <= 240
