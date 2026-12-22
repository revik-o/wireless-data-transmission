import json
from pathlib import Path

OFFICIAL_FILE = Path(__file__).resolve().parent / "official_vectors" / "noise_xx_25519_chachapoly_sha256_vectors.json"


def official_noise_document():
    source = json.loads(OFFICIAL_FILE.read_text(encoding="utf-8"))
    return {
        "vectorSet": "noiseOfficial",
        "protocolName": source["protocolName"],
        "specification": "PROTOCOL.md section 11 item 1; DECISIONS.md D-06 rule 9",
        "notice": "Copied from the official Noise test vectors of noise-c (MIT) and cacophony (Unlicense) with their license notices. Each vector lists the keys, the prologue, the six messages and the handshake hash. Messages 1 to 3 are the handshake messages with their payloads, messages 4 to 6 are transport messages, each written with the cipher state of its sender (the responder sends message 4) and an empty associated data.",
        "sources": source["sources"],
        "cases": [{"name": f"{case['source']}: {case['vector'].get('name', case['vector'].get('protocol_name'))}", **case} for case in source["cases"]],
    }
