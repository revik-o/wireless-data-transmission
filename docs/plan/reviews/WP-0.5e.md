# Reviews: WP-0.5e, CI hardening: package policy checks (FU-58), shared Android SDK setup action (FU-59)

## wdt-code-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.
Blocking (fixed in round 2; superseded by the allowlist model of round 3 and confirmed by the security reviewer's probes):
- wildcard hosts (`https://*.example.com`) passed;
- `script-src-elem` and `script-src-attr` were not judged;
- `blob:` and `filesystem:` were allowed in the script and connect directives;
- inline capabilities in `tauri.conf.json` were never judged.
Non-blocking (fixed): a byte scan for indicator libraries loaded with dlopen; `LC_ALL=C` for readelf, dpkg-deb and rpm; a bare-string `windows` value handled as one entry; worker, frame, child and font directives judged.
Verified OK: composite action inputs go through env, so there is no expression injection; `GITHUB_ENV` writes use constants; path filters; `-unsigned` artifact names.

## wdt-security-reviewer (sonnet), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.
Blocking (fixed in round 3):
- host sources passed in every directive;
- `'strict-dynamic'`, `'unsafe-hashes'`, static nonces and hashes passed;
- Tauri permissions and their scopes were not judged at all (`fs:allow-write-file` with `**`, `shell:allow-execute`, window creation).
Fix: an allowlist model, with one file `tools/package-check/release-policy.json` read by `release_policy.py`:
- CSP: the strict directives accept only `'self'`, `'none'`, `ipc:` and `http://ipc.localhost`; img-src `'self'` and `data:`; style-src* `'self'` and `'report-sample'`; unknown directives fail; `object-src 'none'`, `base-uri 'self'` and `form-action 'none'` are required.
- Permissions: exactly the 14 committed ones; the window-creation permissions are always forbidden; scope `*` fails; `assetProtocol` is judged; capabilities are walked recursively.
Answer to the orchestrator: yes, forbid `blob:` and `filesystem:` in worker-src, child-src and frame-src (blob workers bypass script-src).
Non-blocking (fixed): built index.html rejects `on*` attributes and a CSP meta tag; DT_RPATH and DT_RUNPATH fail; action `--proto-redir '=https'` and input validation; desktop-extended push filter extended.
Deferred to FU-62: devCsp and build provenance, SHA-256 for the cmdline-tools zip, deb and rpm data-file listing, tauri-cli cache key.

## wdt-security-reviewer (sonnet), round 2, 2026-12-22

VERDICT: APPROVE. All three blocking findings closed, re-probed with hostile policies and capabilities; 119 tests pass.
Non-blocking: `release-policy.json` and `release_policy.py` are now the security gate; every change to them needs a security review (orchestrator rule, recorded in STATUS.md).
