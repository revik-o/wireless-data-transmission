from control_message_classifier import (
    FAILURE_BY_TYPE,
    HANDLED_AS_INTERNAL_ERROR,
    MALFORMED_MESSAGE,
    VALID,
    classify_control_message,
    parse_body,
    readable_transfer_identifier,
)
from decoded_form import decoded_form
from json_rule_cases import JSON_RULES
from json_text import compact_text
from message_bases import variant
from message_cases_presence import PRESENCE_FILES
from message_cases_session import SESSION_FILES
from message_cases_transfer import TRANSFER_FILES
from vector_mismatch import require_same

ALL_MESSAGE_FILES = {**SESSION_FILES, **TRANSFER_FILES, **PRESENCE_FILES}
IDENTIFIER_FILES = ("error", "json-rules")
IDENTIFIER_OUTCOMES = (MALFORMED_MESSAGE, HANDLED_AS_INTERNAL_ERROR)
IDENTIFIER_OPTION = "readableTransferIdentifier"


def case_body(type_name, case_spec):
    options = case_spec["options"]
    if "body" in options:
        return options["body"]
    if "text" in options:
        return options["text"].encode("utf-8")
    message = options["message"] if "message" in options else variant(type_name, case_spec["changes"])
    return compact_text(message).encode("utf-8")


def decoded_member(library, body, expected):
    if expected != VALID:
        return {}
    parsed = parse_body(body)
    schema_name = f"{parsed.value['type']}.schema.json"
    decoded = decoded_form(library, parsed.value, library.documents[schema_name], schema_name)
    return {"decoded": decoded} if decoded != parsed.value else {}


def case_schema_name(library, type_name, body):
    parsed = parse_body(body)
    declared = parsed.value.get("type") if parsed and isinstance(parsed.value, dict) else None
    return f"{declared}.schema.json" if f"{declared}.schema.json" in library.documents else f"{type_name}.schema.json"


def identifier_member(file_name, case_spec, body, expected):
    if file_name not in IDENTIFIER_FILES or expected not in IDENTIFIER_OUTCOMES:
        require_same(f"{file_name}: {case_spec['name']} carries no identifier", False, IDENTIFIER_OPTION in case_spec["options"])
        return {}
    computed = readable_transfer_identifier(body)
    require_same(f"{file_name}: {case_spec['name']} identifier", case_spec["options"].get(IDENTIFIER_OPTION, computed), computed)
    return {IDENTIFIER_OPTION: computed}


def build_message_case(library, type_name, case_spec, file_name, label_schema=False):
    body = case_body(type_name, case_spec)
    context = case_spec["options"].get("context")
    declared = case_spec["expected"] or FAILURE_BY_TYPE.get(type_name, MALFORMED_MESSAGE)
    computed = classify_control_message(library, body, context, first_record=type_name == "deviceHello")
    require_same(f"{file_name}: {case_spec['name']}", declared, computed)
    case = {"name": case_spec["name"], "expected": declared, **decoded_member(library, body, declared), **identifier_member(file_name, case_spec, body, declared)}
    case.update({"json": body.decode("utf-8")} if "body" not in case_spec["options"] else {"bodyHex": body.hex()})
    if context:
        case["context"] = context
    if label_schema:
        case["schema"] = case_schema_name(library, type_name, body)
    return case, schema_keywords_reject(library, body)


def schema_keywords_reject(library, body):
    parsed = parse_body(body)
    if parsed is None or not isinstance(parsed.value, dict) or parsed.lexical_failures:
        return False
    schema_name = f"{parsed.value.get('type')}.schema.json"
    return schema_name in library.documents and not library.is_valid(schema_name, parsed.value)


def message_document(library, file_name, groups, statistics, schema):
    cases = []
    for type_name, case_specs in groups:
        for case_spec in case_specs:
            case, rejected_by_schema = build_message_case(library, type_name, case_spec, file_name, label_schema=schema is None)
            cases.append(case)
            statistics.append((file_name, case["expected"], rejected_by_schema))
    return {"vectorSet": "controlMessages", **({"schema": schema} if schema else {}), "cases": cases}


def message_documents(library, statistics):
    documents = {
        f"messages/{file_name}.json": message_document(library, file_name, groups, statistics, None if file_name == "common" else f"{file_name}.schema.json")
        for file_name, groups in ALL_MESSAGE_FILES.items()
    }
    documents["messages/json-rules.json"] = message_document(library, "json-rules", JSON_RULES, statistics, None)
    return documents
