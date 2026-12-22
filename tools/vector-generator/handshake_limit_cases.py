from json_text import compact_text
from handshake_limit_reference import (
    answer_to_initiator_preamble,
    classify_arrival_timeline,
    classify_handshake_frame_length,
    classify_initiator_view_of_responder_preamble,
)
from message_bases import device_hello
from noise_handshake_reference import INITIATOR, RESPONDER, HandshakeFailure, HandshakeState
from noise_session import PREAMBLE_MAGIC, handshake_prologue, initiator_preamble, key_from_label, responder_preamble, run_handshake

CONTROL_INTENT = b'{"connectionPurpose":"control"}'
DEFAULT_PROLOGUE = handshake_prologue(initiator_preamble(), responder_preamble())


def frame_length_cases():
    expectations = {1: (31, 32, 33, 65535), 2: (95, 96, 97, 65535), 3: (64, 65, 320, 321, 65535)}
    reader_of = {1: "responder", 2: "initiator", 3: "responder"}
    cases = []
    for message_number, lengths in expectations.items():
        for length in lengths:
            expected = classify_handshake_frame_length(message_number, length)
            cases.append({"name": f"message {message_number} with a frame length of {length}", "kind": "handshakeFrameLength", "reader": reader_of[message_number], "messageNumber": message_number, "frameLength": length, "expected": expected, **({"bodyIsRead": False} if expected != "valid" else {})})
    return cases


def preamble_cases():
    initiator_views = [
        ("ok, version 1", 1, responder_preamble(1, 0)),
        ("status 01, version unsupported", 1, responder_preamble(0, 1)),
        ("status 01 with selected version 1 is still version unsupported", 1, responder_preamble(1, 1)),
        ("status 01 with selected version 255 is still version unsupported", 1, responder_preamble(255, 1)),
        ("status 02 with selected version 0, busy", 1, responder_preamble(0, 2)),
        ("status 02 with selected version 1, busy", 1, responder_preamble(1, 2)),
        ("status 02 with selected version 2 above the initiator's, busy", 1, responder_preamble(2, 2)),
        ("status 02 with selected version 255, busy", 1, responder_preamble(255, 2)),
        ("status 03, reserved", 1, responder_preamble(1, 3)),
        ("status ff, reserved", 1, responder_preamble(1, 255)),
        ("a non-zero reserved byte 6", 1, PREAMBLE_MAGIC + bytes((1, 0, 1, 0))),
        ("a non-zero reserved byte 7", 1, PREAMBLE_MAGIC + bytes((1, 0, 0, 1))),
        ("a selected version above the initiator's highest", 1, responder_preamble(2, 0)),
        ("a selected version of 255 with status ok", 1, responder_preamble(255, 0)),
        ("a selected version of 0 with status ok", 1, responder_preamble(0, 0)),
        ("wrong magic", 1, b"WDT3" + bytes((1, 0, 0, 0))),
    ]
    cases = [
        {"name": f"initiator reads the responder preamble: {name}", "kind": "preamble", "reader": "initiator", "initiatorHighestVersion": highest, "receivedHex": received.hex(), "expected": classify_initiator_view_of_responder_preamble(highest, received)}
        for name, highest, received in initiator_views
    ]
    responder_views = [
        ("highest version 1", initiator_preamble(1)),
        ("highest version 2, selected 1", initiator_preamble(2)),
        ("highest version 255, selected 1", initiator_preamble(255)),
        ("highest version 0, no common version", initiator_preamble(0)),
        ("wrong magic", b"WDT3" + bytes((1, 0, 0, 0))),
        ("a non-zero reserved byte 5", PREAMBLE_MAGIC + bytes((1, 1, 0, 0))),
        ("a non-zero reserved byte 7", PREAMBLE_MAGIC + bytes((1, 0, 0, 1))),
    ]
    for name, received in responder_views:
        expected, answer = answer_to_initiator_preamble(received)
        cases.append({"name": f"responder reads the initiator preamble: {name}", "kind": "preamble", "reader": "responder", "receivedHex": received.hex(), "expected": expected, **({"answerHex": answer.hex()} if answer else {})})
    return cases


def deadline_cases():
    def item(name, byte_count, first, interval):
        return {"item": name, "byteCount": byte_count, "firstByteAtMilliseconds": first, "byteIntervalMilliseconds": interval}

    def tail(message_three_at, device_hello_at):
        return [item("message 3 frame", 97, message_three_at, 0), item("deviceHello frame", 60, device_hello_at, 0)]

    scenarios = [
        ("message 1 arrives one byte per 100 ms and completes in time", [item("preamble", 8, 0, 0), item("message 1 frame", 34, 100, 100)] + tail(3500, 3600)),
        ("message 1 arrives one byte per 200 ms and misses the frame deadline", [item("preamble", 8, 0, 0), item("message 1 frame", 34, 100, 200)] + tail(7000, 7100)),
        ("message 1 completes at 4,983 ms, 33 intervals of 151 ms", [item("preamble", 8, 0, 0), item("message 1 frame", 34, 0, 151)] + tail(5000, 5100)),
        ("message 1 completes at 5,016 ms, 33 intervals of 152 ms", [item("preamble", 8, 0, 0), item("message 1 frame", 34, 0, 152)] + tail(5100, 5200)),
        ("a silent peer never sends the preamble", [item("preamble", 8, 5001, 0)]),
        ("every frame is in time and the phase passes 10 seconds before message 3 is complete", [item("preamble", 8, 4000, 0), item("message 1 frame", 34, 8000, 0)] + tail(12000, 12100)),
        ("every frame is in time and the deviceHello completes at 9,900 ms", [item("preamble", 8, 3300, 0), item("message 1 frame", 34, 6600, 0)] + tail(9000, 9900)),
        ("every frame is in time and the deviceHello completes at 9,999 ms", [item("preamble", 8, 3000, 0), item("message 1 frame", 34, 6000, 0)] + tail(9000, 9999)),
        ("every handshake frame is in time and the deviceHello completes at 10,001 ms", [item("preamble", 8, 3000, 0), item("message 1 frame", 34, 6000, 0)] + tail(9000, 10001)),
        ("every handshake frame is in time and the deviceHello is 6 seconds after message 3, the frame deadline does not apply to it", [item("preamble", 8, 1000, 0), item("message 1 frame", 34, 2000, 0)] + tail(3000, 9000)),
    ]
    initiator_scenarios = [
        ("the preamble answer and message 2 are in time and the responder's deviceHello completes at 9,900 ms", [item("preamble answer", 8, 1000, 0), item("message 2 frame", 98, 2000, 0), item("deviceHello frame", 60, 9900, 0)]),
        ("a silent responder never sends the preamble answer", [item("preamble answer", 8, 5001, 0)]),
        ("the preamble answer arrives one byte per 800 ms and completes at 5,600 ms", [item("preamble answer", 8, 0, 800)]),
        ("message 2 arrives one byte per 100 ms after the preamble answer and misses the frame deadline", [item("preamble answer", 8, 0, 0), item("message 2 frame", 98, 100, 100), item("deviceHello frame", 60, 10000, 0)]),
        ("message 2 arrives one byte per 50 ms and completes at 4,850 ms", [item("preamble answer", 8, 0, 0), item("message 2 frame", 98, 0, 50), item("deviceHello frame", 60, 5000, 0)]),
        ("every frame is in time and the responder's deviceHello completes at 10,001 ms", [item("preamble answer", 8, 3000, 0), item("message 2 frame", 98, 6000, 0), item("deviceHello frame", 60, 10001, 0)]),
        ("the responder's deviceHello is 8 seconds after message 2, the frame deadline does not apply to it", [item("preamble answer", 8, 500, 0), item("message 2 frame", 98, 1000, 0), item("deviceHello frame", 60, 9000, 0)]),
    ]
    responder_trickle_scenarios = [
        ("message 3 arrives one byte per 100 ms after message 1 and misses the frame deadline", [item("preamble", 8, 0, 0), item("message 1 frame", 34, 100, 0), item("message 3 frame", 97, 200, 100), item("deviceHello frame", 60, 10000, 0)]),
        ("message 3 arrives one byte per 40 ms and completes at 4,040 ms", [item("preamble", 8, 0, 0), item("message 1 frame", 34, 100, 0), item("message 3 frame", 97, 200, 40), item("deviceHello frame", 60, 4100, 0)]),
    ]
    cases = []
    for reader, reader_scenarios in (("responder", scenarios + responder_trickle_scenarios), ("initiator", initiator_scenarios)):
        for name, items in reader_scenarios:
            expected, fails_at = classify_arrival_timeline(items)
            cases.append({"name": f"{reader}: {name}" if reader == "initiator" else name, "kind": "deadline", "reader": reader, "clock": "test clock, 0 ms when the connection is accepted or established", "items": items, "expected": expected, **({"failsAtMilliseconds": fails_at} if fails_at is not None else {})})
    return cases


def device_hello_version_cases():
    cases = []
    for protocol_version, expected in ((1, "valid"), (2, "protocolViolation"), (255, "protocolViolation")):
        cases.append({"name": f"deviceHello with protocolVersion {protocol_version} after a preamble that selected version 1", "kind": "deviceHelloVersion", "selectedVersion": 1, "deviceHelloJson": compact_text({**device_hello(), "protocolVersion": protocol_version}), "expected": expected})
    return cases


def first_label_where(prefix, accepts):
    for counter in range(1000):
        keys = labelled(f"{prefix} {counter}")
        if accepts(keys):
            return keys
    raise ValueError(f"no keys for {prefix}")


def labelled(label):
    return {name: key_from_label(f"{label} {name}") for name in ("initiatorStatic", "initiatorEphemeral", "responderStatic", "responderEphemeral")}


def flip_last(buffer):
    buffer[-1] ^= 1
    return buffer


def flip_at(position):
    def change(buffer):
        buffer[position] ^= 1
        return buffer
    return change


def drop_last(buffer):
    return buffer[:-1]


def append_zero(buffer):
    return buffer + b"\x00"


def initiator_reads(keys, prologue, message_two):
    initiator = HandshakeState(INITIATOR, prologue, keys["initiatorStatic"], keys["initiatorEphemeral"])
    initiator.write_message(b"")
    return classify_read(initiator, message_two)


def responder_reads_message_three(keys, prologue, message_one, message_three):
    responder = HandshakeState(RESPONDER, prologue, keys["responderStatic"], keys["responderEphemeral"])
    responder.read_message(message_one)
    responder.write_message(b"")
    return classify_read(responder, message_three)


def classify_read(state, message):
    message_number = state.next_message_number
    length = classify_handshake_frame_length(message_number, len(message))
    if length != "valid":
        return length
    try:
        state.read_message(message)
    except HandshakeFailure as failure:
        return failure.kind
    return "valid"


def tamper_cases():
    keys = labelled("tamper")
    result = run_handshake(DEFAULT_PROLOGUE, keys, CONTROL_INTENT)
    message_one, message_two, message_three = result["messages"]
    wrong_prologues = [
        ("a prologue that starts with WDT/1", b"WDT/1 prologue" + initiator_preamble() + responder_preamble()),
        ("a responder preamble that selects version 2", handshake_prologue(initiator_preamble(), responder_preamble(2))),
    ]
    padded_intent = CONTROL_INTENT + b" "
    reorder_keys = first_label_where("reorder", lambda candidate: reorder_is_decryption_failure(candidate, padded_intent))
    reorder_one, reorder_two, reorder_three = run_handshake(DEFAULT_PROLOGUE, reorder_keys, padded_intent)["messages"]
    toward_initiator = [
        ("message 2 with its last byte flipped", keys, message_two, flip_last),
        ("message 2 with a flipped byte of the encrypted static key", keys, message_two, flip_at(40)),
        ("message 2 truncated to 95 bytes", keys, message_two, drop_last),
        ("message 2 extended to 97 bytes", keys, message_two, append_zero),
        ("message 1 delivered as message 2", keys, message_one, lambda buffer: buffer),
    ]
    cases = []
    for name, case_keys, original, change in toward_initiator:
        received = bytes(change(bytearray(original)))
        cases.append(initiator_case(name, case_keys, DEFAULT_PROLOGUE, received))
    cases.append(initiator_case("message 3 of 96 bytes delivered as message 2, reordered", reorder_keys, DEFAULT_PROLOGUE, reorder_three))
    for name, prologue in wrong_prologues:
        cases.append(initiator_case(f"message 2 written under {name}", keys, DEFAULT_PROLOGUE, run_handshake(prologue, keys, CONTROL_INTENT)["messages"][1]))
    for name, prologue in wrong_prologues:
        cases.append(responder_case(f"message 3 written under {name}", keys, DEFAULT_PROLOGUE, message_one, run_handshake(prologue, keys, CONTROL_INTENT)["messages"][2]))
    toward_responder = [
        ("message 3 with its last byte flipped", keys, message_one, message_three, flip_last),
        ("message 3 with a flipped byte of the encrypted static key", keys, message_one, message_three, flip_at(10)),
        ("message 3 truncated by one byte, still within 65 to 320", keys, message_one, message_three, drop_last),
        ("message 3 truncated to 64 bytes", keys, message_one, message_three, lambda buffer: buffer[:64]),
        ("message 3 extended by one byte", keys, message_one, message_three, append_zero),
        ("message 2 of 96 bytes delivered as message 3, reordered", keys, message_one, message_two, lambda buffer: buffer),
    ]
    for name, case_keys, prior, original, change in toward_responder:
        cases.append(responder_case(name, case_keys, DEFAULT_PROLOGUE, prior, bytes(change(bytearray(original)))))
    return cases


def reorder_is_decryption_failure(candidate, payload):
    result = run_handshake(DEFAULT_PROLOGUE, candidate, payload)
    return len(result["messages"][2]) == 96 and initiator_reads(candidate, DEFAULT_PROLOGUE, result["messages"][2]) == "handshakeDecryptionFailed"


def initiator_case(name, keys, prologue, received):
    return {
        "name": name,
        "kind": "tamperedMessage",
        "reader": "initiator",
        "prologueHex": prologue.hex(),
        "initiatorStaticPrivateKeyHex": keys["initiatorStatic"].hex(),
        "initiatorEphemeralPrivateKeyHex": keys["initiatorEphemeral"].hex(),
        "receivedMessageNumber": 2,
        "receivedMessageHex": received.hex(),
        "expected": initiator_reads(keys, prologue, received),
    }


def responder_case(name, keys, prologue, message_one, received):
    return {
        "name": name,
        "kind": "tamperedMessage",
        "reader": "responder",
        "prologueHex": prologue.hex(),
        "responderStaticPrivateKeyHex": keys["responderStatic"].hex(),
        "responderEphemeralPrivateKeyHex": keys["responderEphemeral"].hex(),
        "receivedMessageOneHex": message_one.hex(),
        "receivedMessageNumber": 3,
        "receivedMessageHex": received.hex(),
        "expected": responder_reads_message_three(keys, prologue, message_one, received),
    }


def handshake_limit_document():
    cases = frame_length_cases() + preamble_cases() + deadline_cases() + device_hello_version_cases() + tamper_cases()
    return {"vectorSet": "handshakeLimits", "specification": "PROTOCOL.md 4.1, 4.2, 5 and section 11 item 15", "cases": cases}
