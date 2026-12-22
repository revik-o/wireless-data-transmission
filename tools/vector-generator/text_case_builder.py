from control_message_classifier import VALID, parse_body
from decoded_form import decoded_form
from json_text import compact_text
from vector_mismatch import require_same


def build_text_cases(library, label, raw_cases, classify, schema_name):
    cases = []
    for name, message, declared in raw_cases:
        text = message if isinstance(message, str) else compact_text(message)
        require_same(f"{label}: {name}", declared, classify(library, text.encode("utf-8")))
        case = {"name": name, "json": text, "expected": declared}
        if declared == VALID:
            parsed = parse_body(text.encode("utf-8")).value
            decoded = decoded_form(library, parsed, library.documents[schema_name], schema_name)
            case.update({"decoded": decoded} if decoded != parsed else {})
        cases.append(case)
    return cases
