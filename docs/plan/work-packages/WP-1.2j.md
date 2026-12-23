# WP-1.2j: Vectors for PROTOCOL revision "2026-12-24, FU-85"

- Owner agent: wdt-test-engineer
- Lane: E (exclusive)
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/`, `docs/protocol/schemas/` (only if needed)
- Tags: protocol
- Depends on: WP-1.3f (6ba396e)

## Scope (read the PROTOCOL.md revision entry "2026-12-24, FU-85" first, then 4.3, 4.9, section 8)

1. Regenerate all vectors for the new revision.
2. Add scenario cases from the reference model for the new deadlines on unknown sessions: an offer that waits for a decision gets `busy` at exactly the 120 s decision deadline (open 1 ms before); Pings alone do not keep a bound unknown session open; a running transfer's session closes when the transfer ends. Use the existing `localState` sync conventions; no close-then-connect races.
3. If the decision deadline touches the reliability tables (`transition_tables.json`), keep the completeness check green and say what changed; the architect said no state machine change.

## Acceptance

`python3 tools/vector-generator/generate_vectors.py` then `--check`; `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`; style gate clean. Keep temp output small (the /tmp volume is tight). Report under 8 lines: CHANGED PATHS, new counts, commands.
