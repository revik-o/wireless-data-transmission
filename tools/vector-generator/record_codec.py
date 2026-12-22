import struct

CONTROL_MESSAGE = 1
DATA_SEGMENT = 2
CHUNK_END = 3
PING = 4
PONG = 5
MAXIMUM_PLAINTEXT_BYTES = 65519
MAXIMUM_SEGMENT_PAYLOAD_BYTES = 65506


def control_record(text):
    return bytes([CONTROL_MESSAGE]) + text.encode("utf-8")


def data_segment_record(entry_index, chunk_index, segment_offset, payload):
    return bytes([DATA_SEGMENT]) + struct.pack(">III", entry_index, chunk_index, segment_offset) + payload


def chunk_end_record(entry_index, chunk_index, chunk_length, digest):
    return bytes([CHUNK_END]) + struct.pack(">III", entry_index, chunk_index, chunk_length) + digest


def ping_record():
    return bytes([PING])


def pong_record():
    return bytes([PONG])
