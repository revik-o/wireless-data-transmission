# Reviews: WP-1.2i

## wdt-code-reviewer (opus)
- Round 1 REQUEST_CHANGES: schema allowed `pairingToken` with every purpose; close-then-connect race in admission scenarios; no 0.0.0.0 interface case; untracked files.
- Round 2 APPROVE.
- Round 3 (token-slot and binding rules) APPROVE. Non-blocking cleanups in FU-84.

Architect confirmed the defaults (different token gives pairingRejected; reset-raced handshake gives untrustedPeer), the token is allowed only with `control`, and a test-only loopback option (4.6). Committed together with WP-1.3f.
