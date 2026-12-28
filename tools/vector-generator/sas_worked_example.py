import re

from sas_reference import sas_code, sas_commitment

EXAMPLE_PATTERN = re.compile(
    r"^- Example: with `handshakeHash` = bytes `(?P<hashFirst>[0-9a-f]{2})` to `(?P<hashLast>[0-9a-f]{2})`, "
    r"`responderNonce` = `(?P<responderFirst>[0-9a-f]{2})` to `(?P<responderLast>[0-9a-f]{2})` and "
    r"`initiatorNonce` = `(?P<initiatorFirst>[0-9a-f]{2})` to `(?P<initiatorLast>[0-9a-f]{2})`, "
    r"`commitment` is `(?P<commitment>[0-9a-f]{64})`, `sasBytes` is `(?P<sasBytes>[0-9a-f]{16})`, "
    r"and the code is (?P<code>\d{6})\.$",
    re.MULTILINE,
)


class WorkedExampleViolation(Exception):
    pass


def byte_run(first, last):
    return bytes(range(int(first, 16), int(last, 16) + 1))


def read_worked_example(protocol_text):
    match = EXAMPLE_PATTERN.search(protocol_text)
    if match is None:
        raise WorkedExampleViolation("PROTOCOL.md 4.4 has no worked example of the expected form")
    return {
        "handshakeHash": byte_run(match["hashFirst"], match["hashLast"]),
        "responderNonce": byte_run(match["responderFirst"], match["responderLast"]),
        "initiatorNonce": byte_run(match["initiatorFirst"], match["initiatorLast"]),
        "commitment": match["commitment"],
        "sasBytes": match["sasBytes"],
        "code": match["code"],
    }


def verify_worked_example(protocol_text):
    example = read_worked_example(protocol_text)
    commitment = sas_commitment(example["handshakeHash"], example["responderNonce"]).hex()
    sas_bytes, sas_number = sas_code(example["handshakeHash"], example["responderNonce"], example["initiatorNonce"])
    computed = {"commitment": commitment, "sasBytes": sas_bytes.hex(), "code": f"{sas_number:06d}"}
    differences = [f"{name}: the text says {example[name]}, the reference computes {value}" for name, value in computed.items() if value != example[name]]
    if differences:
        raise WorkedExampleViolation("\n".join(differences))
