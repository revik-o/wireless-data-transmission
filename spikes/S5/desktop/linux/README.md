# Spike S5, Linux half (WP-0.S5a)

Question: per Linux file manager and per display server, what can WDT integrate today (file manager entries, path hand-over, clipboard monitoring), and how. Throw-away code, its own Cargo project (`[workspace]` in `Cargo.toml`), not a member of `desktop/`.

Host of the measurements (2026-12-21): Debian 13, Nautilus 48.3, Dolphin 25.04.3 (KF 6.13), Nemo 6.4.5, Thunar 4.20.2, KWin 6.3.6, GNOME Shell and Mutter 48.7, wayland-protocols 1.44, Xephyr. Caja is not installed.

## Commands

```
cd spikes/S5/desktop/linux
cargo test && cargo clippy --all-targets -- -D warnings && cargo fmt --check
cargo build
(cd ../../../S6/desktop/tools/fake-input && cargo build)
bash scripts/run_file_manager_matrix.sh <output directory>
bash scripts/run_wayland_clipboard.sh kde <output directory>
bash scripts/run_wayland_clipboard.sh gnome <output directory>
bash scripts/test_private_session.sh
```

The manual `run_*` scripts start a whole KDE or GNOME session that the owner's per-user DrKonqi can watch: running them can file crash records in `~/.cache/drkonqi/crashes` or show DrKonqi notices in the owner's session when the private services die at teardown (`KDE_DEBUG=1` is exported, which does not cover `gjs-console`). The automated tests file none. On release the scripts and `PrivateSession` stop the bus first, unmount any FUSE mount under the private runtime folder (`xdg-document-portal` mounts `doc` there) and repeat search, SIGTERM, wait, SIGKILL until no process names the private bus or runtime folder.

`cargo test` needs `dbus-daemon`, `kwin_wayland`, `Xephyr`, `desktop-file-validate`, `xmllint` and `bash`. A missing tool fails the test, it never skips. Every test and script starts its own private D-Bus session with a cleared environment (the scripts re-execute themselves under `env -i` and refuse to run when `DISPLAY`, `WAYLAND_DISPLAY`, `WAYLAND_SOCKET`, `SESSION_MANAGER`, `XAUTHORITY`, `DBUS_SESSION_BUS_ADDRESS` or `XDG_DATA_DIRS` is set; `tests/private_environment.rs` pins the same for test children), a temporary home, a private `XDG_RUNTIME_DIR` and `ulimit -c 0` so no core dump reaches the owner's coredump handler. Leftover processes of a session are found by their `DBUS_SESSION_BUS_ADDRESS` or `DBUS_STARTER_ADDRESS`, which activated services receive as `<address>,guid=...`. The X11 tests run Xephyr on a spare display number (70 and up) inside the Xwayland display of a private `kwin_wayland --virtual`, because Xephyr itself needs a host display and the owner's display must never be it. The file manager script drives the real file managers inside a private `kwin_wayland --virtual` with the fake input tool of spike S6 (`org_kde_kwin_fake_input`), clicking at coordinates measured on this host (1280 by 800 screen). It will need new coordinates on another theme or version.

Binaries: `wdt-desktop` is the stub (`--send [--] <paths or file URIs>`, `--primary` serves the single instance hand-over), it appends one JSON line per invocation to `$XDG_DATA_HOME/wdt-spike-s5/deliveries.jsonl`, with the raw bytes of every path in hexadecimal. `s5-install-entries <root inside the temporary folder>` writes the entry files. `s5-x11-clipboard watch|own` and `s5-wayland-clipboard list|watch|own` are the clipboard probes.

## Matrix 1: file manager entries

M = measured by running the real file manager and clicking the entry (`scripts/run_file_manager_matrix.sh`, 44 selected items; observations marked "ad hoc" were made by hand in an earlier session and are not scripted: 1 folder and 43 files with spaces, Cyrillic, Japanese, `'`, `"`, `$`, backtick, leading dash, `%20`, `;`, a newline and one invalid UTF-8 byte; 30 of them are "many N.dat"). D = documented or reasoned, not run. H2 = needs a real desktop.

| Row | Entry file (private `XDG_DATA_HOME` or `XDG_CONFIG_HOME`) | Wayland session (kwin virtual) | X11 session | Notes |
|---|---|---|---|---|
| Dolphin | `kio/servicemenus/wdt-send.desktop`, executable | M: top level entry, 1 invocation, 44 of 44 paths, 43 exact | D (same code path, the display backend is not involved) | The invalid UTF-8 name arrives as U+FFFD, so that path is lost. `Type=Application` loads (scripted) and passes `desktop-file-validate` (tested); `Type=Service` (KDE documentation) loaded too in an ad hoc run, and the generic validator rejects it. Whether the executable bit is needed was not tested |
| Nautilus | script `nautilus/scripts/Send with WDT` reading `NAUTILUS_SCRIPT_SELECTED_URIS` | M: Scripts submenu, 1 invocation, 44 of 44 exact | D | Arguments are base names and the cwd is the folder, and Nautilus corrupts `%` in them (`percent%20name.txt` reached the script as `percent0name.txt`; ad hoc observation with a probe script, not scripted). The URI variable is percent encoded, so it survives newlines and `%`. One environment string is limited to 131072 bytes (measured: `exec` fails with "Argument list too long"), so a very large selection never reaches the script. The label cannot be translated. A `nautilus-python` extension (top level item, translated label) needs `python3-nautilus`, not installed: D |
| Nemo | `nemo/actions/wdt-send.nemo_action`, `Quote=double`, `Exec=wdt-desktop --send -- %F` | M: top level entry, 1 invocation, 44 of 44 exact | D | Not a desktop file, so `desktop-file-validate` does not apply (the test pins that). The log line "missing dependency" seen at start (ad hoc) is about another action |
| Thunar, custom action | `Thunar/uca.xml` (XML, well formed, checked with `xmllint`) | M: top level entry, 1 invocation, 44 of 44 exact | D | `uca.xml` is the user's own file, which Thunar rewrites when the user edits actions: installing means merging XML into it |
| Thunar, Send To | `Thunar/sendto/wdt-send.desktop` | M: 2 invocations for one click on a mixed selection, `[1, 43]` paths (the folder alone, then the files), 44 of 44 exact | D | With `MimeType=application/octet-stream;inode/directory;` the entry was not offered for a `text/plain` file; without `MimeType` it is (ad hoc observation, not scripted). A lone folder works |
| Caja | script `caja/scripts/Send with WDT` reading `CAJA_SCRIPT_SELECTED_URIS` (same generator as Nautilus) | D (not installed; the variable name and folder come from Caja's documentation) | D | `caja-actions` not considered: another package |

Validators (all in `tests/entry_file_validation.rs`, each with a proof that the tool rejects a broken file): `desktop-file-validate` accepts the Dolphin and Thunar Send To files; `xmllint --noout` accepts `uca.xml`; `bash -n` accepts both scripts.

Conflict for the architect: the brief asks for a Thunar custom action in `uca.xml`; OS_INTEGRATION.md says Send To and "never edit the user's `uca.xml`". Measured: Send To works but starts the command twice for a mixed selection; `uca.xml` starts it once but is the user's file. Both generators exist.

## Matrix 2: path hand-over to a running instance

Read, not changed: `tauri-plugin-single-instance` 2.5.5, `src/platform_impl/linux.rs`, and `desktop/src-tauri/src/second_launch_handler.rs`, `launch_arguments.rs`. The Linux mechanism: the session bus name `<identifier>.SingleInstance` (`com.revik.wdt.SingleInstance`), object path `/com/revik/wdt/SingleInstance`, interface `org.SingleInstance.DBus`, method `ExecuteCallback(as argv, s cwd)`. The second process calls it from the plugin's setup and exits 0; without a session bus it starts normally.

| Check | State | How |
|---|---|---|
| Second launch hands its paths to the first instance | M on a replica of the interface (zbus 6.8.0), not on the real Tauri app: `tests/single_instance_forwarding.rs` | With no instance the stub handles the paths itself (proof the path is alive), with a primary it forwards, absolute paths, file URIs and a relative name (resolved against the forwarded cwd) arrive |
| Non UTF-8 path survives | M: no. The plugin sends `Vec<String>` made with `to_string_lossy`, so `bad-\xff-name.txt` arrives with U+FFFD | test `a_path_that_is_not_utf8_is_changed_on_the_way_through_the_bus` |
| Real Tauri app receives it | D | needs `cargo tauri dev` in a private session: left to WP-5.2 |

What WP-5.2 must do: add a `--send` form (this spike's `SendRequest` in `src/send_request.rs` is a tested starting point: `--`, absolute paths, `file://` decoding, remote locations refused, names that start with dashes). Today `LaunchArguments::parse` drops every argument that starts with `--` (a file named `--x` and the flag itself) and `handle_second_launch` ignores the forwarded working directory and the paths. Merge launches that arrive within a short window into one offer (Thunar Send To launches twice). Treat a received path that contains U+FFFD and does not exist as a rejected path with a notification, because the bus cannot carry the original bytes (Dolphin loses them even earlier). Keep entries calling one command with `--` and absolute paths or file URIs, never a shell string (OS_INTEGRATION.md "Rules for every integration").

## Matrix 3: clipboard monitoring

| Display server | State | Evidence |
|---|---|---|
| X11 | M | `tests/x11_clipboard.rs`: XFixes 5.0 selection notify on `CLIPBOARD` and `PRIMARY`; a change by another client was seen 0.6 ms after the owner call (asserted under 250 ms); an idle watcher process used 0 clock ticks in 2 s, so it blocks in `wait_for_event` and does not poll; reading text (`UTF8_STRING`), a file list (`text/uri-list`, `\r\n` separated) and the `x-kde-passwordManagerHint` target works through `ConvertSelection`; a read is not a change. Known gap: INCR transfers for large data are not implemented; the reader polls for 5 ms steps only inside one bounded read (3 s) |
| KDE Wayland | M | `tests/wayland_data_control.rs` and `scripts/run_wayland_clipboard.sh kde`: KWin 6.3.6 offers `zwlr_data_control_manager_v1` version 2 and `zwp_primary_selection_device_manager_v1` 1, `wl_data_device_manager` 3, and does not offer `ext_data_control_manager_v1`. A client with no window and no focus saw a change by another client after 1.3 ms, read text, `text/uri-list` and the password manager hint. The `wayland.app` table lists `ext-data-control-v1` for KWin 6.7 (marker meaning not stated on the page), so WP-4.2 needs both protocols: prefer `ext` when offered, fall back to `wlr`. Only `wlr` is implemented in the spike; `ext` has the same events (D) |
| GNOME Wayland | M that data control is absent, D for the consequence | `scripts/run_wayland_clipboard.sh gnome` ran `gnome-shell --headless --wayland` 48.7: 37 globals, among them `wl_data_device_manager` 3 and `zwp_primary_selection_device_manager_v1` 1, no `zwlr_data_control_manager_v1`, no `ext_data_control_manager_v1`; the watcher fails with "the compositor offers no data control protocol". `libmutter-16.so.0` has no data control strings, `libkwin.so.6` has `zwlr_data_control_*`. Documentation: mutter issue 524 asks for `wlr-data-control` (https://gitlab.gnome.org/GNOME/mutter/-/issues/524); the `wayland.app` table of `ext-data-control-v1` shows Mutter 51 without support (https://wayland.app/protocols/ext-data-control-v1). Consequence: no background monitoring, `wl_data_device` gives selection data only to a window with keyboard focus, so CLIPBOARD.md's "Send clipboard" action in the focused window is the path. Whether X11 clients inside Xwayland see Wayland copies through the selection bridge was not measured: H2 on a real GNOME |
| Windows | out of scope (WP-0.S5b) | |

Sensitive content: the `x-kde-passwordManagerHint` value `secret` is readable on X11 and on `wlr` data control (tests assert `is_marked_secret`). KDE and KeePassXC set it; GNOME is not measured.

## New crates (all added to the spike only)

| Crate | Version | License | Use |
|---|---|---|---|
| x11rb | 0.14.0 | MIT OR Apache-2.0 | XFixes, selections, pure Rust connection |
| wayland-client | 0.31.15 | MIT | Wayland connection, no `unsafe` in our code |
| wayland-protocols-wlr | 0.3.12 | MIT | `zwlr_data_control_v1` |
| zbus | 6.8.0 | MIT | Single instance replica (6.x has no blocking API; `tokio` feature) |

VERSION_BASELINE.md rows exist for zbus 6.6.0, tokio 1.54.2 and bon 3.10.3; the lock file resolved zbus 6.8.0, tokio 1.55.0 and bon 3.11.0. Transitive: wayland-backend 0.3.17, wayland-scanner 0.31.11, wayland-sys 0.31.11 (MIT), x11rb-protocol 0.14.0 (MIT OR Apache-2.0).

## Take over

WP-5.2: the generators in `src/file_manager_entry.rs` (labels in English, Russian and Ukrainian), the Nautilus script based on URIs, Nemo `Quote=double`, Dolphin `Type=Application`, the `SendRequest` parser, the launch merge window and the lossy path rule above, a "Remove integrations" action that deletes exactly these files.
WP-4.2: `SelectionWatcher` (XFixes, blocking), `DataControlWatcher` (wlr now, ext too), the three targets read (`text`, `text/uri-list`, password manager hint), `ClipboardObservation`, the GNOME fallback.

## Known gaps

A cleared selection (an empty offer) is dropped silently by `DataControlWatcher`, so WP-4.2 must decide what clearing the clipboard means; X11 file manager runs, Caja, `nautilus-python`, the real Tauri hand-over, `ext-data-control`, INCR, GNOME Xwayland bridge, the Dolphin executable bit, entry names in other languages inside Nautilus and Caja scripts.
