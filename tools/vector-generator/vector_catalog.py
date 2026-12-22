from connection_intent_cases import connection_intent_cases
from control_message_classifier import (
    classify_connection_intent,
    classify_discovery_datagram,
    classify_discovery_payload,
    classify_trace_line,
)
from discovery_cases import datagram_cases, discovery_cases
from json_text import compact_text
from message_vector_files import message_documents
from path_cases import collision_document, name_mapping_document, path_rules_document
from qr_cases import address_document, code_documents
from resume_cases import resume_document
from sas_cases import hkdf_document, sas_document
from text_case_builder import build_text_cases
from trace_cases import classify_trace_history, sequence_cases, trace_line_cases
from vector_mismatch import require_same


def text_document(library, vector_set, schema_name, raw_cases, classify):
    return {"vectorSet": vector_set, "schema": schema_name, "cases": build_text_cases(library, vector_set, raw_cases, classify, schema_name)}


def datagram_document(library):
    cases = []
    for name, datagram, declared in datagram_cases():
        require_same(f"datagrams: {name}", declared, classify_discovery_datagram(library, datagram))
        cases.append({"name": name, "datagramHex": datagram.hex(), "expected": declared})
    return {"vectorSet": "discoveryPayloads", "cases": cases}


def trace_documents(library):
    lines = []
    for name, line, declared in trace_line_cases():
        text = compact_text(line)
        require_same(f"trace: {name}", declared, classify_trace_line(library, text))
        lines.append({"name": name, "json": text, "expected": declared})
    sequences = []
    for name, runs, declared, outcome in sequence_cases():
        require_same(f"trace sequence: {name}", (declared, outcome), classify_trace_history(library, runs, classify_trace_line))
        sequences.append({"name": name, "runs": runs, "expected": declared, **({"outcome": outcome} if outcome else {})})
    return {
        "trace/lines.json": {"vectorSet": "traceLines", "schema": "trace-event.schema.json", "cases": lines},
        "trace/sequences.json": {"vectorSet": "traceSequences", "cases": sequences},
    }


def build_documents(library, statistics):
    documents = message_documents(library, statistics)
    documents["noise/connection-intent.json"] = text_document(
        library, "connectionIntent", "connection-intent.schema.json", connection_intent_cases(), classify_connection_intent
    )
    documents["discovery/payloads.json"] = text_document(library, "discoveryPayloads", "discovery-payload.schema.json", discovery_cases(), classify_discovery_payload)
    documents["discovery/datagrams.json"] = datagram_document(library)
    documents["qr/codes.json"] = code_documents()
    documents["qr/addresses.json"] = address_document()
    documents["paths/rules.json"] = path_rules_document()
    documents["paths/name-mapping.json"] = name_mapping_document()
    documents["paths/collisions.json"] = collision_document()
    documents["sas/hkdf-rfc5869.json"] = hkdf_document()
    documents["sas/codes.json"] = sas_document()
    documents.update(trace_documents(library))
    documents["resume/states.json"] = resume_document(library)
    return documents
