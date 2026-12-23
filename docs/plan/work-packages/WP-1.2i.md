# WP-1.2i: Vectors for PROTOCOL revision "2026-12-23, WP-1.3c"

- Owner agent: wdt-test-engineer
- Lane: E (exclusive)
- Path scope: `tools/vector-generator/`, `docs/protocol/schemas/connection-intent.schema.json`, `docs/protocol/vectors/`
- Tags: protocol
- Depends on: WP-1.3c (be4ec85)

## Scope (read the PROTOCOL.md revision entry "2026-12-23, WP-1.3c" first, then 4.3, 4.6, 4.8 and section 8)

1. `connection-intent.schema.json` gains the optional `pairingToken` (same token syntax as the QR token, PROTOCOL 4.8). Regenerate `noise/connection-intent.json` with valid and invalid cases for it (missing, valid, wrong syntax, wrong type, duplicate member).
2. Scenario vectors (`scenarios/trust.json` or `scenarios/pairing.json`, whichever the existing structure fits):
   - a valid-token holder admitted when all 4 unknown-session slots are full, and not counted against them; its `pairingRequest` with a different token is refused;
   - an invalid or expired token in the intent gets the normal unknown-session limit (`limitExceeded` as the only record, then close);
   - over the unknown-device limit: `error limitExceeded` as the only record after the responder check, then close;
   - an identity reset closes every open session, including an unknown device's pairing session, and a handshake from the older identity generation is closed at the responder check;
   - hidden mode with the pairing screen closed: no listening socket (express as a listener-state expectation if the scenario format allows; otherwise report it as not expressible).
3. If the per-interface listener rule (one socket per allowed local IPv4 address, never 0.0.0.0) can be expressed as data, add cases; otherwise say so.
4. Every new case comes from the generator's reference logic, not hand-written expectations. Keep the generator's completeness checks green.

## Acceptance

`python3 tools/vector-generator/generate_vectors.py` then `--check`; `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`; style gate clean on `tools/vector-generator`. Report under 12 lines: CHANGED PATHS, new case counts per file, commands, any rule not expressible as data.
