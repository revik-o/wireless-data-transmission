---
name: wdt-checkpoint
description: Prepare a human test checkpoint (H1-H4 from MASTER_PLAN.md) - build installable artifacts, add the reliability lab summary, select the manual checklist section, start the promotion freeze, and write docs/plan/checkpoints/H<n>.md telling the project owner exactly what to install, test and report back. Use when a checkpoint milestone is reached or when the user types /wdt-checkpoint.
---

Prepare checkpoint $ARGUMENTS. If no number is given, use the next checkpoint in `docs/plan/MASTER_PLAN.md` whose work packages are all committed.

1. Confirm every work package the checkpoint needs is committed and pushed, and that CI for the current HEAD is green (`docs/plan/STATUS.md`, `git status -sb`, `gh run list --branch v2.0.0-AI-agents --limit 1`). Confirm no engineer has uncommitted work. If anything is missing, list it and stop.
2. Build the artifacts from HEAD and note the commit SHA:
   - Android: `cd android && ./gradlew assembleLegacyDebug assembleModernDebug`. Note both APK paths.
   - Desktop: prefer the CI artifacts of the run for this commit, and link the Linux and Windows bundles. Build locally only when CI artifacts are missing.
   - Peers for the owner's lab: `cd desktop && cargo build -p wdt-cli --release`, and the jvm-peer distribution from `android/core/jvm-peer`.
3. Write `docs/plan/checkpoints/H<n>.md` (round 2, 3 and so on get a "Round" heading in the same file). Put on top:
   - Commit SHA under test. The owner tests exactly this commit, and `main` will receive exactly this commit.
   - What changed since the last checkpoint, in five lines or fewer.
   - Exactly what to install on which device: the KitKat phone gets the legacy APK, newer phones get the modern APK, then Windows and Linux.
   - The reliability lab summary for this commit: the SLO table from `docs/testing/TRANSFER_RELIABILITY.md` with the latest results and links to the reports.
   - Known limitations, so the owner does not report them as bugs.
   - How to report results: fill the Pass/Fail column, or reply in chat with step numbers. To pass the checkpoint, the owner writes `Result: PASSED` with the date at the top of the round.
   Then copy the matching section from `docs/testing/MANUAL_TEST_CHECKLIST.md`, including the real-device reliability campaign steps.
4. If MASTER_PLAN.md lists a promotion after this checkpoint (H2, H3, H4), record the promotion freeze in `docs/plan/STATUS.md`: started, checkpoint, SHA under test. H1 starts no freeze.
5. Commit both files: `git add -- <files>`, `git commit -m "Checkpoint H<n>: prepared" -- <files>`, and push.
6. Tell the user in ten lines or fewer what to test and where the file is. For H2, H3 and H4, add that `/wdt-promote` opens the pull request into `main` once they write `Result: PASSED`. Then wait. Never mark a checkpoint passed yourself.
