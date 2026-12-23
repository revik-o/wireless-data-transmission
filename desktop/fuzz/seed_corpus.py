import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SeedSource:
    file_pattern: str
    member_name: str
    is_hexadecimal: bool
    prefix: bytes = b""


CONTROL_MESSAGE_RECORD_TYPE = b"\x01"
ANNOUNCE_DATAGRAM_HEADER = b"WDTD\x01\x01"

SEED_SOURCES_BY_TARGET = {
    "record_decoder": (
        SeedSource("records/records.json", "recordHex", True),
        SeedSource("records/records.json", "recordHeaderHex", True),
        SeedSource("messages/*.json", "json", False, CONTROL_MESSAGE_RECORD_TYPE),
    ),
    "control_message_decoder": (SeedSource("messages/*.json", "json", False),),
    "connection_intent_decoder": (SeedSource("noise/connection-intent.json", "json", False),),
    "discovery_datagram_decoder": (
        SeedSource("discovery/datagrams.json", "datagramHex", True),
        SeedSource("discovery/payloads.json", "json", False, ANNOUNCE_DATAGRAM_HEADER),
    ),
    "qr_pairing_code_parser": (SeedSource("qr/codes.json", "uri", False),),
}


def member_texts(document, member_name):
    if isinstance(document, dict):
        for name, value in document.items():
            if name == member_name and isinstance(value, str):
                yield value
            else:
                yield from member_texts(value, member_name)
    elif isinstance(document, list):
        for value in document:
            yield from member_texts(value, member_name)


def seeds_of(document, seed_source):
    for text in member_texts(document, seed_source.member_name):
        payload = bytes.fromhex(text) if seed_source.is_hexadecimal else text.encode("utf-8")
        yield seed_source.prefix + payload


def seeds_for_target(vectors_directory, target_name):
    seeds = set()
    for seed_source in SEED_SOURCES_BY_TARGET[target_name]:
        for vector_file in sorted(Path(vectors_directory).glob(seed_source.file_pattern)):
            document = json.loads(vector_file.read_text(encoding="utf-8"))
            seeds.update(seeds_of(document, seed_source))
    return sorted(seeds)


def write_seeds(seeds, corpus_directory):
    corpus_directory = Path(corpus_directory)
    corpus_directory.mkdir(parents=True, exist_ok=True)
    for seed in seeds:
        (corpus_directory / hashlib.sha1(seed).hexdigest()).write_bytes(seed)
    return len(seeds)
