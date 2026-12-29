# WP-1.2t: Vectors for pairing and sessions: check order, place, rates, pause, crossing starts, own key (FU-125 package 2a)

- Owner agent: wdt-test-engineer
- Lane: E exclusive (lanes A and B are idle)
- Path scope: `docs/protocol/vectors/`, `tools/vector-generator/`
- Tags: `protocol`
- Depends on: WP-1.2s. Blocks WP-1.3p, WP-1.3q, WP-1.4c, WP-1.4e.
- Size: at most 1,500 changed lines written by hand; generated vector files do not count

## Goal

`scenarios/` describes the behaviour of one device under test for every pairing and session rule that D-91 and D-92 added, so that the Rust session (WP-1.3p, WP-1.3q) and the Kotlin session (WP-1.4c, WP-1.4e) are built against the same cases.

## Read first

PROTOCOL.md 4.3, 4.4, 4.7, 4.8, 4.9, 8 and section 11 items 19 and 20; D-91 and D-92; `docs/plan/reviews/WP-1.2s.md` (harness format: `sendSas`, `sasMessage`, `localState.shownCode`); the existing `scenario_pairing_cases.py` and `scenario_trust_cases.py`.

## Scope

1. Every case of section 11 item 19 that has no vector yet: the code exchange as the initiator and as the responder; SAS messages in QR pairing; the order of the checks (4.8 rule 1), one case for each line and one for each neighbouring pair; the rates; the pairing place; paused strangers; both users starting at once; two `control` sessions without a first message.
2. From item 20: only "Own key (4.3)", and the first-message and Ping cases of an unknown `control` session if they are missing.
3. Not here, these are WP-1.2u: offers and the code, the sender's release, restarts, "listed while trusted, removed, restarted", peer scoping, revocation with open transfers.
4. The generator computes the expected outcome from a reference of the rules (the table of who holds the place, the ordered checks, the timers), not from a hand-written answer per case. Its tests catch planted errors in the reference: two checks exchanged, a timer 1 ms off, `busy` that is not counted, a trusted device counted among the strangers, a pause that counts an attempt without a code, the wrong fingerprint surviving a crossing.
5. New files where a file would become hard to read (for example `scenarios/pairing-place.json`); the vectors README lists them, and describes every new action or expectation of the harness format. Add as little new format as possible: both languages must implement it.

If the hand-written part would pass 1,500 lines, stop with a report and propose the cut.

## Acceptance

- `python3 tools/vector-generator/generate_vectors.py --check`, the generator tests and the schema test pass; style gate.
- A table in the report: each sentence of item 19 and its case names, so that a gap is visible. List every sentence of the specification that was unclear or that contradicts another; choose no meaning silently.
- Unchanged: every vector file outside `scenarios/` and the README; name existing cases that changed.
- Run the Rust and Kotlin conformance suites once and list what fails now (new cases that the harness cannot run yet), for WP-1.3p and WP-1.4c; change no code there. Say how the vectors can be pushed without a red CI, for example because the suites list their files.
- No git writes. Report under 40 lines beside the table, CHANGED PATHS.
