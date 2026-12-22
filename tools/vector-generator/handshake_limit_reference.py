FRAME_DEADLINE_MILLISECONDS = 5000
PHASE_DEADLINE_MILLISECONDS = 10000
DEVICE_HELLO_ITEM = "deviceHello frame"
MESSAGE_LENGTHS = {1: (32, 32), 2: (96, 96), 3: (65, 320)}
LENGTH_FAILURE = "handshakeMessageLength"
PREAMBLE_INVALID = "preambleInvalid"
SUPPORTED_VERSION = 1
MAGIC = b"WDT2"


def classify_handshake_frame_length(message_number, frame_length):
    minimum, maximum = MESSAGE_LENGTHS[message_number]
    return "valid" if minimum <= frame_length <= maximum else LENGTH_FAILURE


def classify_initiator_view_of_responder_preamble(initiator_highest_version, preamble):
    if preamble[:4] != MAGIC or preamble[6:8] != bytes(2):
        return PREAMBLE_INVALID
    selected_version, status = preamble[4], preamble[5]
    if status == 1:
        return "versionUnsupported"
    if status == 2:
        return "busy"
    if status >= 3 or selected_version == 0 or selected_version > initiator_highest_version:
        return PREAMBLE_INVALID
    return "valid"


def answer_to_initiator_preamble(preamble):
    if preamble[:4] != MAGIC or preamble[5:8] != bytes(3):
        return PREAMBLE_INVALID, None
    if preamble[4] == 0:
        return "versionUnsupported", MAGIC + bytes([0, 1, 0, 0])
    return "valid", MAGIC + bytes([min(preamble[4], SUPPORTED_VERSION), 0, 0, 0])


def classify_arrival_timeline(items):
    waiting_since = 0
    for item in items:
        complete = item["firstByteAtMilliseconds"] + (item["byteCount"] - 1) * item["byteIntervalMilliseconds"]
        frame_limit = PHASE_DEADLINE_MILLISECONDS if item["item"] == DEVICE_HELLO_ITEM else waiting_since + FRAME_DEADLINE_MILLISECONDS
        if complete > frame_limit or complete > PHASE_DEADLINE_MILLISECONDS:
            return "handshakeDeadline", min(frame_limit, PHASE_DEADLINE_MILLISECONDS)
        waiting_since = complete
    if items[-1]["item"] != DEVICE_HELLO_ITEM:
        raise ValueError("the handshake phase ends with the deviceHello frame")
    return "valid", None
