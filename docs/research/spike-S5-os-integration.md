# Spike S5: operating system integration

Linux half: WP-0.S5a (Rust, `spikes/S5/desktop/linux/`), December 2026. Review: `docs/plan/reviews/WP-0.S5a.md`. Full matrix, entry files, scripts and known gaps: `spikes/S5/desktop/linux/README.md`. The Windows half (WP-0.S5b: shell entries, Send To, path forwarding, sparse package) is added to this file when it is done.

## 1. Question

Which file managers can offer "Send with WDT", how do they hand over the selected paths, and can the desktop app watch the clipboard on X11, KDE Wayland and GNOME Wayland? What must WP-5.2 (Linux desktop integration) and WP-4.2 (desktop clipboard monitoring) do?

## 2. Answer

- Every tested file manager can offer the entry, but each passes paths differently, and two lose or duplicate them unless the entry is written carefully:
  - Dolphin: a KIO service menu with `Type=Application` loads and validates; it delivered 43 of 44 paths exactly. A name that is not valid UTF-8 arrives with U+FFFD, so that file cannot be opened.
  - Nautilus: a script entry gets base names and corrupts `%` in its arguments; the script must read `NAUTILUS_SCRIPT_SELECTED_URIS`, which gave 44 of 44 exact. An environment string over 131072 bytes fails to start the script ("Argument list too long"), so very large selections need a fallback.
  - Nemo: a `.nemo_action` with `Quote=double` gave 44 of 44 exact.
  - Thunar: a custom action in `uca.xml` gave 44 of 44 in one call, but it lives in the user's own file. The Send To entry starts the command twice for a selection that mixes a folder and files (one call per group).
  - Caja: not installed on this host, documented only.
- Path forwarding to a running instance: the Tauri single-instance plugin hands `argv` and the working folder to the first instance over the session bus (`com.revik.wdt.SingleInstance`, `ExecuteCallback(as, s)`) and converts paths lossily (U+FFFD). Measured on a zbus replica of the interface; the real app was not run. The existing launch code drops every argument starting with `--`, including `--send`, and `handle_second_launch` ignores the working folder and the paths.
- WP-5.2 therefore needs: a short merge window that joins several launches of one user action (Thunar Send To), a rule for paths that contain U+FFFD (report them as not sendable instead of failing silently), URI input for Nautilus, and a fallback for selections too large for the environment.
- Clipboard monitoring:
  - X11: XFixes 5.0 selection notify saw a change by another client in 0.4 to 0.6 ms; an idle watcher used no CPU in 2 s, so no polling is needed. `UTF8_STRING`, `text/uri-list` and the password manager hint `x-kde-passwordManagerHint` are readable. Large transfers (INCR) are not implemented in the spike.
  - KDE Wayland: KWin 6.3.6 offers `zwlr_data_control_manager_v1` version 2 and no `ext_data_control_manager_v1`. A client without a window saw a change in 1.3 ms and read text, the URI list and the secret hint. The production client must accept both protocols (newer KWin offers `ext_data_control`).
  - GNOME Wayland: gnome-shell 48.7 offers no data-control protocol (37 globals checked headless). No background monitoring on GNOME; "Send clipboard" works from the focused WDT window. Whether the Xwayland bridge helps is unmeasured (H2).

## 3. How it was measured

Real Dolphin, Nautilus, Nemo and Thunar in a private `kwin_wayland --virtual` session, driven by the spike S6 fake-input tool, on a 44-item selection with hostile names (spaces, Cyrillic, Japanese, quotes, `$`, backtick, leading dash, `%20`, newline, one invalid UTF-8 byte). Clipboard watchers against a private Xephyr nested in that kwin's Xwayland, against the kwin itself, and against headless gnome-shell. Every child runs with a cleared environment, a temporary home, a private runtime folder and a private bus, and the cleanup stops the bus first, then every process on it or under its runtime folder, and unmounts FUSE mounts there.

During development the spike touched the owner's session three times (a nested window on the owner's display, file manager `--version` runs in the owner's home, and portal services started under the owner's runtime folder). The rules that prevent this are in `docs/knowledge/LESSONS_LEARNED.md` (2026-12-21, WP-0.S5a).

## 4. Matrix, Linux

M = measured, D = documented, H2 = needs a real desktop at checkpoint H2.

| Integration | Wayland (KWin, private) | X11 |
|---|---|---|
| Dolphin service menu | M (43/44, invalid UTF-8 lost) | D |
| Nautilus script with URIs | M (44/44) | D |
| Nemo action | M (44/44) | D |
| Thunar custom action | M (44/44, one call) | D |
| Thunar Send To | M (44/44, two calls for a mixed selection) | D |
| Caja | D | D |
| Single instance forwarding | D (replica M, lossy) | D |

| Clipboard | X11 (Xephyr) | KDE Wayland | GNOME Wayland |
|---|---|---|---|
| Change seen without focus, no polling | M | M (`zwlr_data_control` v2) | not possible (no protocol), M |
| Text and URI list readable | M | M | focused window only, H2 |
| Password manager hint readable | M | M | H2 |

## 5. Open for the architect and later work packages

- Thunar: OS_INTEGRATION.md says Send To and never edit `uca.xml`; Send To launches twice for a mixed selection. Decided in D-67: Thunar keeps Send To; the merge window joins the two launches.
- CLIPBOARD.md and OS_INTEGRATION.md: protocol names, the GNOME limit, the Nautilus URI rule, Dolphin `Type=Application`, Nemo `Quote=double`, the lossy single-instance path: folded in by D-67.
- A cleared selection (`Selection` with no offer) is dropped silently by the Wayland watcher; WP-4.2 must report it.

## 6. Windows 11 (WP-0.S5b)

Target: Windows 11 x64 only (D-66). The workstation has no Windows machine. This half is documented artifacts plus a parser that compiles for `x86_64-pc-windows-msvc` and is unit tested on Linux. Full matrices with a source per cell are in `spikes/S5/desktop/windows/README.md` (Matrix 1 to 5).

- Context menu: per-user verbs under `HKCU\Software\Classes` for `*`, `Directory` and `Directory\Background`, written as an NSIS fragment (`artifacts/shell_entries.nsh`, install and uninstall macros) and a `.reg` file. If no `MultiSelectModel` is set, Windows uses `Document`, and the entry disappears above 15 selected items. The artifacts set `Player`, which raises the limit to 100 items (Microsoft, verb selection model). Whether Explorer starts one process per item with `%1` is not stated by Microsoft: H2.
- Send To: a shortcut in `$SENDTO` running `wdt-desktop.exe send --`. That all paths arrive in one call is not confirmed by any Microsoft source: H2 (OS_INTEGRATION.md still says "one call").
- Command-line length: `CreateProcessW` allows 32,767 characters, but the static verb page limits verbs to 2,000. The two conflict: H2.
- `"%V"` at a drive root becomes `"C:\"`, and the trailing backslash swallows the following arguments under the C runtime parsing rules. Candidate fix `"%V\."`: H2.
- Parser (D-67 point 1): M by unit tests. `file://host/share/x` maps to the UNC path `\\host\share\x` on Windows, while the Linux half refuses other hosts. Resolved by D-69: both systems refuse any host other than empty or `localhost`, and no URI becomes a UNC path.
- Hand-over loss: tauri-plugin-single-instance 2.5.5 (`src/platform_impl/windows.rs`) converts the arguments (line 128) and the working folder (line 124) with `to_string_lossy`, and the receiver decodes with `from_utf8_lossy` (line 217). An unpaired surrogate therefore becomes U+FFFD, which D-67 reports as "name could not be read". Valid Unicode and `file://` URIs survive. On a 10 s timeout or a missing window the plugin only logs a warning and exits (lines 37, 148, 154, 160), so the send request is lost silently. WP-5.1 or WP-3.2 must handle this.
- Sparse package (optional Phase 5): manifest, `IExplorerCommand` COM handler, signing and development certificate steps documented. The whole row is D, with H2 for a later trial. No COM code.
- A `windows-latest` CI job (lane E) could turn several D cells into CI-W: the crate tests including the surrogate test, `makensis` on the fragment, `reg import` followed by `reg query`, and a `ShellExecute` launch with 20 paths. Explorer menus and Send To stay H2.

## 7. Notes for WP-5.1 from the WP-0.S5b review

- `file://C:/x` (a drive letter in the host slot) becomes the bogus UNC path `\\C:\x`. Refuse a host that contains `:`, and decide this together with the UNC question.
- `%5C` and `%2F` decode into path separators, and the UNC host is neither decoded nor validated. Canonicalization and the "not found" reason must cover both.
- The NSIS macro writes `$0` without `Push` and `Pop`. Save the register or use a named variable.
- `$SENDTO` has no all-users variant. Use a per-user install; WP-5.1 decides per-user entries for an MSI install together with WP-8.4 (D-69). Cite the NSIS "Constants" reference.
- The tests for relative names and UNC paths are near-tautological on Linux. Test `\foo` and `C:foo` on a Windows runner.
