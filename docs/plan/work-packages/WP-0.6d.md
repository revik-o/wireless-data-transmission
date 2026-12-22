# WP-0.6d: Design and performance docs catch-up, DS1 ends at windowShown on Linux

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `docs/design/DESIGN_INVENTORY.md`, `docs/design/DESIGN_TOKENS.md`, `docs/design/FIGMA_HANDOFF.md`, `docs/testing/PERFORMANCE.md`, `tools/performance-lab/`
- Tags: none
- Depends on: WP-0.4h, WP-0.6a, WP-0.6b, WP-0.6c and the architect batch 5 docs (3d464a1), committed
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

The design and performance documents describe what WP-0.4h to WP-0.6c built. The desktop startup metric DS1 ends at the `windowShown` trace mark on Linux, as D-57 point 11 now says (see its status note in `docs/architecture/DECISIONS.md`).

## Scope

1. Apply the architect's patch `docs/plan/work-packages/attachments/WP-0.6d-design-docs.patch` with `git apply`. It touches DESIGN_INVENTORY.md, DESIGN_TOKENS.md, FIGMA_HANDOFF.md and PERFORMANCE.md.
   - If it no longer applies cleanly, apply it by hand with the same content.
   - Do not commit the patch file's deletion. The orchestrator handles that.
2. `tools/performance-lab/startup_metrics.py`:
   - On Linux, DS1 ends at the `windowShown` mark, read from the trace with its `revealedBy` field.
   - On Windows, DS1 stays at `windowCreated`, because `windowShown` there comes from a `show()` on a window that is already visible.
   - Pick the end mark from the platform recorded in the trace, or from the run's platform if the trace has none. Report which.
   - Unit tests cover both platforms and a trace without `windowShown`. That case is an error on Linux, not a silent fallback.
   - Update the tool's README if it documents DS1.

## Acceptance criteria

1. `cd tools/performance-lab && python3 -B -m unittest discover -s tests -t .` passes.
2. A sample recorded trace in the existing tests computes DS1 at `windowShown` on Linux.
3. The four documents match the architect's patch content and contain no broken links. Check the relative links you touch.
4. The style gate is clean on `tools/performance-lab`.

## Notes from the orchestrator

- Report under 15 lines: CHANGED PATHS, commands with results.
