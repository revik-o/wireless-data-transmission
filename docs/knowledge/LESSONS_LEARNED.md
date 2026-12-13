# Lessons learned

One line per lesson: date, area, what went wrong or what worked, and what to do next time. Newest first. Agents read this before starting a work package in the same area.

- 2026-12-13, tooling: the workstation has no pip or venv, so the style gate's tree-sitter wheels are not installed. Extract the pinned wheels from tools/style-gate/requirements.txt into the scratchpad and run the gate with PYTHONPATH pointing there; change nothing in the system.
- 2026-12-13, Rust: a tokio broadcast receiver reports `Lagged(n)` when it falls behind. Never map it to `None`: surface it to the subscriber, or a terminal event can vanish silently (WP-0.4a review).
- 2026-12-13, planning: Android multicast cannot be tested between the emulator and the host (NATed network). Cover discovery with fakes in unit tests and on real Wi-Fi at H1.
