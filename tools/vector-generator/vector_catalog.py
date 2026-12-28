from connection_intent_cases import connection_intent_cases
from control_message_classifier import (
    classify_connection_intent,
    classify_discovery_datagram,
    classify_discovery_payload,
    classify_trace_line,
)
from digest_cases import digest_documents
from discovery_cases import datagram_cases, discovery_cases
from handshake_limit_cases import handshake_limit_document
from hostile_key_cases import hostile_document
from json_text import compact_text
from listener_cases import listener_document
from long_component_cases import long_component_documents
from message_vector_files import message_documents
from noise_handshake_cases import handshake_documents
from official_noise_cases import official_noise_document
from path_cases import collision_document, name_mapping_document, path_rules_document
from peer_text_cases import peer_text_document
from qr_cases import address_document, code_documents
from record_cases import frame_document, record_document
from report_check_cases import report_check_document
from reliability_catalog import build_reliability
from scenario_catalog import build_scenarios
from resume_cases import resume_document
from resume_journal_digest_cases import journal_digest_document
from sas_cases import commitment_check_document, hkdf_document, sas_document
from stream_order_cases import stream_order_document
from text_case_builder import build_text_cases
from transition_tables import load_tables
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
    documents["qr/listener-addresses.json"] = listener_document()
    documents["paths/rules.json"] = path_rules_document()
    documents["paths/name-mapping.json"] = name_mapping_document()
    documents["paths/collisions.json"] = collision_document()
    documents["text/peer-text.json"] = peer_text_document()
    documents["sas/hkdf-rfc5869.json"] = hkdf_document()
    documents["sas/codes.json"] = sas_document()
    documents["sas/commitment-checks.json"] = commitment_check_document()
    documents["noise/official-noise-vectors.json"] = official_noise_document()
    documents["noise/hostile-public-keys.json"] = hostile_document()
    documents["noise/handshake-limits.json"] = handshake_limit_document()
    documents.update(handshake_documents())
    documents.update(digest_documents())
    documents.update(long_component_documents())
    documents["records/records.json"] = record_document()
    documents["records/frames.json"] = frame_document()
    documents["records/stream-order.json"] = stream_order_document()
    documents.update(trace_documents(library))
    documents["resume/states.json"] = resume_document(library)
    documents["resume/journal-digests.json"] = journal_digest_document(library)
    documents["resume/report-checks.json"] = report_check_document(library)
    reliability, _ = build_reliability(library, load_tables())
    documents.update(reliability)
    documents.update(build_scenarios(library))
    return documents
