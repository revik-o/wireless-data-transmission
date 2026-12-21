# WP-0.5d-fix: Emulator CI: KVM permission race on the API 19 job

- Owner agent: wdt-devops-engineer
- Lane: E exclusive
- Path scope: `.github/workflows/android-emulator.yml`
- Tags: none
- Depends on: WP-0.5d (5d29240), committed
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit. The orchestrator commits after the review.

## Goal

The first push run of `android-emulator.yml` (run 50882980995 on 5d29240) was red. The API 37 job passed. The API 19 job failed in the step "Give the runner user access to KVM": after the udev rule, `udevadm control --reload-rules` and `udevadm trigger --name-match=kvm`, the check `test -w /dev/kvm` failed with exit code 1 and printed nothing else. After this WP, the step waits until the permission change is applied, and it explains a real failure.

## Scope

1. After `udevadm trigger`, wait for udev to finish (`udevadm settle` with a timeout), then check `test -w /dev/kvm`.
2. If the check still fails, print diagnostics before failing: `ls -l /dev/kvm`, whether `/dev/kvm` exists at all, `id`, and `grep -c -E 'vmx|svm' /proc/cpuinfo`. The next red run then tells KVM-less runners apart from permission problems.
3. Keep failing closed: no fallback to software emulation, no `continue-on-error`.

## Acceptance criteria

1. actionlint reports 0 findings, and the YAML loads.
2. The next push run (the push trigger is path-filtered to the workflow file) is green on both jobs, or, if the runner truly lacks KVM, red with the diagnostics. Report which one; the orchestrator watches the run.

## Notes from the orchestrator

- Do not rerun the failed run in place of a fix. Report under 15 lines.
