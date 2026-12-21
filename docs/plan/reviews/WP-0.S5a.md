# WP-0.S5a reviews

## Engineer report, round 0 (summary, 2026-12-21)

Incidents (reported by the engineer, surfaced to the owner):
1. Xephyr was started once with the owner's `DISPLAY` (:1): a nested window showed on the owner's screen for about a minute, then was killed. Tests now run Xephyr inside the Xwayland of a private `kwin_wayland --virtual`.
2. `nautilus|dolphin|nemo|thunar --version` ran outside a private session and touched the owner's home (`~/.local/share/nautilus/tags/meta.db`, `~/.config/xfce4/xfconf/`, `~/.cache/tracker3`) and started `gvfsd-trash` (pid 65441) on the owner's bus.
3. Two test runs started `dbus-daemon` with the owner's environment; activated portal services used the real `/run/user/1001`, leaving about 15 `xdg-desktop-portal-kde` crash records in `~/.cache/drkonqi/crashes` (10:26 to 10:47). Fixed: every child runs with a cleared environment and a temporary home.
- Leftover temporary folders the engineer could not delete (auto mode blocked `rm -r`): `/tmp/s5-home*`, `/tmp/s5-home-explore.*`, `/tmp/s5-runtime.*` (two with stale fuse mounts), `/tmp/s5-configuration.*`, `/tmp/s5-validate.UZYlL8ny`.

Result:
- Tests: 29 unit, 18 integration (single instance forwarding, X11 clipboard, Wayland data control, entry file validation); clippy, fmt clean; no `unsafe`; real style gate 27 files, no problems.
- File managers (real, in private `kwin_wayland --virtual`, 44-item selection with hostile names): Dolphin service menu 44/44 but invalid UTF-8 becomes U+FFFD; Nautilus scripts must read `NAUTILUS_SCRIPT_SELECTED_URIS` (argv corrupts `%`; over 131072 bytes fails to exec); Nemo `Quote=double` 44/44; Thunar `uca.xml` 44/44 in one call, Thunar Send To starts the command twice for a mixed selection; Caja D.
- Single instance: plugin forwards `argv` and cwd over D-Bus lossily (U+FFFD); real app not run (D). Existing `LaunchArguments::parse` drops `--send`; `handle_second_launch` ignores cwd and paths.
- Clipboard: X11 XFixes sees a change in 0.6 ms with no polling; KWin 6.3.6 offers `zwlr_data_control_manager_v1` v2 (no `ext_data_control`), windowless client sees changes in 1.3 ms; GNOME 48.7 offers no data-control protocol.
- Conflict for the architect: brief asked for a Thunar `uca.xml` action, OS_INTEGRATION.md says Send To and never edit `uca.xml`.
- Size about 3,600 lines (over M). New crates: x11rb 0.14.0, wayland-client 0.31.15, wayland-protocols-wlr 0.3.12, zbus 6.8.0.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Urgent, outside the code: 12 `xdg-desktop-portal-kde` processes (pids 80828 80991 81097 81215 81405 81514 81623 81733 82446 82616 82785 82959, started 10:41 to 10:46, before the 10:48 fix) still run in the owner's session under `systemd --user`, with the owner's display and runtime folder and dead private bus addresses. Not stopped by agents; surfaced to the owner. `~/.cache/drkonqi/crashes` holds 451 records; the 10:49 to 11:00 ones come from post-fix matrix runs (systemd-coredump files them in the owner's home).

Blocking:
- `tests/support/mod.rs:217,230`, `scripts/private_session.sh:45`: cleanup matches `DBUS_SESSION_BUS_ADDRESS=<address>` exactly; activated services get `<address>,guid=...` and escape (how the portals outlived their tests). Match exact or followed by `,`, check `DBUS_STARTER_ADDRESS` too, unit test with `,guid=`. The S6 copy has the same bug.
- `scripts/run_file_manager_matrix.sh:3-5`, `scripts/run_wayland_clipboard.sh:3-5`: the `env -i` re-exec is skipped when `S5_CLEAN_ENVIRONMENT` is already set, so owner variables (`SESSION_MANAGER`, `XAUTHORITY`, `XDG_DATA_DIRS`) can reach the file managers. Refuse when `DISPLAY`, `WAYLAND_DISPLAY`, `WAYLAND_SOCKET`, `SESSION_MANAGER`, `XAUTHORITY` or `DBUS_SESSION_BUS_ADDRESS` is set after the re-exec, or always re-exec.
- Builder rule: `EntryFile` (`src/file_manager_entry.rs:61-84,103`), `SelectionChange` (`x11_selection_watcher.rs:318`), `ClipboardChange` (`data_control_watcher.rs:492`), `BoundSession` (`wayland_session.rs:80`), `PrivateSession` (`tests/support/mod.rs:110`).

Non-blocking: matrix script continues when the kwin socket never appears, and exits before its cleanup trap (`run_file_manager_matrix.sh:15,37,43-47`); add `ulimit -c 0` to both scripts; verify the Xephyr host display's lock file belongs to our kwin child (`tests/support/mod.rs:164-170`); `env_clear()` for validators (`tests/entry_file_validation.rs:489-495,571-576`); misnamed test (`tests/wayland_data_control.rs:306-314`); cleared selection dropped silently (`data_control_watcher.rs:442`, Known gaps); README:29,30,33 ad-hoc observations presented as measured.

Safety by reading: every Rust test child uses `env_clear()` with private HOME, XDG folders, runtime folder and bus; Xephyr nests only in a private kwin's Xwayland; clients use explicit sockets. Tests run by the reviewer: all pass, no new folders, processes or crash records.

## Engineer report, fix round 1 (summary, 2026-12-21)

- Blocking fixed: `src/bus_environment_match.rs` `environment_belongs_to_bus` (exact, `,guid=`, `DBUS_STARTER_ADDRESS`; 5 unit tests) used by `tests/support/mod.rs` and `scripts/private_session.sh`; `refuse_inherited_session_variables` (exit 3) after the `env -i` re-exec in both scripts, each variable tested in `scripts/test_private_session.sh`; `tests/private_environment.rs` (3 tests: no owner variables, exactly the private bus, core limit 0); bon builders on the five structs.
- Non-blocking fixed: `ulimit -c 0` in scripts and through a `sh -c` wrapper for test children; trap set before any early exit, exit 1 without a kwin socket; Xephyr host display lock must belong to our kwin; validators `env_clear()`; test renamed; README known gaps and ad-hoc marks.
- Commands: all tests pass (34 lib + 21 integration), clippy, fmt clean, real style gate 29 files. Matrix, KDE and GNOME clipboard scripts rerun with the same results.
- Process check: none of the engineer's processes remain (orchestrator confirmed; the 13th portal process is the owner's own, pid 3210, from 2026-12-20). Crash records went from 451 to 456 during the script runs (11:15: `kdeconnectd`, `kactivitymanagerd`, 3 `gjs-console` inside the private sessions, filed in-process by KCrash or DrKonqi, not by core dumps); the tests alone produced none.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: REQUEST_CHANGES

- Round 1 blocking items and safety items confirmed fixed (`bus_environment_match.rs` used at `tests/support/mod.rs:252` and `private_session.sh:138`; refusal after re-exec at line 9 of both scripts; five builders; `ulimit` wrapper keeps the pid; trap order; Xephyr lock check; validators `env_clear()`; `tests/private_environment.rs`).
- New blocking: `tests/support/mod.rs:258-276` `Drop for PrivateSession`: the reviewer's `cargo test` run left `xdg-document-portal` (pid 127937) and its `fusermount3` (127943) alive for over 3 hours under the owner's `systemd --user`, with a private environment and a FUSE mount at `<runtime>/doc`. The orchestrator confirmed the private environment, saw that SIGTERM did not stop the portal, stopped both with SIGKILL and the mount went away. Required: stop the bus first, then loop search, SIGTERM, wait, SIGKILL until nothing matches or a deadline; `fusermount3 -u -z <runtime>/doc` before `remove_dir_all`; same in `release_session_processes` in `scripts/private_session.sh`; a test that proves an activated service runs (for example a Ping to `org.freedesktop.portal.Documents`), drops the session, and asserts no process matches and the runtime folder is gone.
- Non-blocking: KCrash records come from the owner's per-user DrKonqi; `KDE_DEBUG=1` would not cover `gjs-console`; scripts are manual and tests file none: add a README line and optionally export `KDE_DEBUG=1`. Builders still missing for `AtomTable` (`src/x11_atoms.rs:29`) and `SelectionReader` (`src/x11_selection_reader.rs:45`).

## Engineer report, fix round 2 (summary, 2026-12-21)

- `Drop for PrivateSession`: children and bus stopped first, then a loop (deadline 15 s): `fusermount3 -u -z` for every mount under the private runtime folder, search by bus address (with or without `,guid=`, also `DBUS_STARTER_ADDRESS`) and by runtime path in `/proc/*/cmdline` (the `fusermount3` helper has no bus variable), SIGTERM, 700 ms, SIGKILL; `remove_dir_all` only afterwards. `scripts/private_session.sh` `release_session_processes` does the same (20 rounds, dry run kept).
- New test `dropping_a_session_stops_activated_services_and_unmounts_and_removes_the_runtime_folder` (pings `org.freedesktop.portal.Documents`, proves it runs, then no process, no mount, no folder); matching case in `test_private_session.sh` (activated 3, leftovers 0, mounts 0).
- `KDE_DEBUG=1` in both manual scripts and a README paragraph on DrKonqi records; builders for `AtomTable` and `SelectionReader`.
- `cargo test` 5 runs, all pass; clippy, fmt clean; real style gate 29 files. After the runs: no private-session process or `s5-` mount (orchestrator confirmed independently), crash records unchanged at 456.

## wdt-code-reviewer, round 3 (confirmation)

Verdict: APPROVE

- Cleanup can only reach the private runtime folder: the Rust mount scan matches mount points under `<private runtime>/`; the cmdline match uses the unique `/tmp/s5-runtime.<pid>-<nanos>` path; the shell helpers match `"$runtime_directory/"` and run only after `require_private_session`. Drop test proves the Documents portal ran, then no process, mount or folder.
- Two test runs: 56 passed each; no `s5-` mount or process afterwards; the owner's `xdg-document-portal` (pid 2549) and its `fusermount3` on `/run/user/1001/doc` still run; crash records unchanged.
- Non-blocking (FU-44): direct guards in `list_runtime_directory_processes` and `unmount_runtime_directory_mounts` against an empty runtime folder value; `session_process_identifiers` should match the runtime path followed by `/`.

## Outcome

Approved by wdt-code-reviewer round 3. Security review not run (spike, no shipped surface); safety of the test harness was reviewed in all three rounds. Owner-session incidents during development are listed in the engineer report above and in STATUS.md.
