# WP-0.S7: Spike: how Windows ends a stranger's connection (probe of D-90)

- Owner agent: wdt-test-engineer
- Lane: E exclusive (a spike in Rust and a workflow file; lanes A and B are idle and committed)
- Path scope: `spikes/S7/desktop/`, `.github/workflows/spike-s7.yml`, `docs/research/spike-S7-stranger-close.md`
- Tags: none (spike, no product code)
- Depends on: D-90. Blocks lane B: Desktop Windows is red until its result is built.
- Size: at most 800 changed lines (OR-4 rule 5); stop with a report before passing it

## Goal

One CI run on Windows answers the open facts of D-90, so that the choice between its ways a, b, c and d follows from the table there.

## Read first

D-90 in `docs/architecture/DECISIONS.md`, above all point 4 (the probe) and its table from result to choice; `docs/plan/reviews/WP-1.3n.md` for the evidence so far.

## Scope

1. `spikes/S7/desktop`: an own Cargo workspace with one program that uses plain sockets and no product code. The recipes, peers and values are those of D-90 point 4; that list wins over this one:
   - recipes 0 (reset without an end), 1 (today), 2 (zero linger before the end), 3 (`SD_BOTH` before the close), 4 (linger of 1 s), 5 (end only when everything is acknowledged, by `SIO_TCP_INFO`); each with a silent peer that never ends, one that ended before, and one that ends during the wait;
   - an honest peer that starts to read after 2 s, with recipes 1 to 5;
   - the counters over time for four kinds of peer, compared with the peer's own `BytesIn`;
   - how long and how much Windows keeps: 600 s of `netstat`, default and 8 KiB buffers, nonpaged pool for 100 connections, measured first and alone.
2. Every result is one line that a script and a person can read, with the recipe, the peer, the measured bytes and times, and the outcome. A recipe that fails its expectation is a result, not an error: the program ends with an error only when it could not measure. At the end it prints which row of the table in D-90 applies.
3. The program also runs on Linux with the recipes that exist there, so that it can be tried here first.
4. `.github/workflows/spike-s7.yml`: runs on `windows-latest` and `windows-11-arm`, on a push that changes `spikes/S7/**` or the workflow itself, and by hand. Job limit 25 minutes, `fail-fast` off, the output kept as an artifact. Actions pinned by SHA as in the other workflows, `permissions: contents: read`, no secrets, no cache. Check first whether Rust is on the ARM image and install it the way the other workflows do if not.
5. `docs/research/spike-S7-stranger-close.md`: the method, what is measured on Linux, and an empty results table for Windows, which is filled after the run.

The `unsafe` calls that `SIO_TCP_INFO` needs are allowed in this spike only. Code rules hold as elsewhere: no comments, full names.

## Acceptance

Build, `clippy -D warnings` and `fmt` clean on Linux; a clippy or check run for `x86_64-pc-windows-msvc` if it is possible here; the Linux run with its output; `actionlint` or a YAML parse; the script tests of `.github/scripts/tests` that check workflows; style gate. The spike is deleted with its workflow by the WP that builds the chosen way (D-75). No git writes. Report under 25 lines with the Linux results, what cannot be checked here, CHANGED PATHS.
