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

- Thunar: OS_INTEGRATION.md says Send To and never edit `uca.xml`; Send To launches twice for a mixed selection. Decide which entry ships (FU-45).
- CLIPBOARD.md and OS_INTEGRATION.md: protocol names, the GNOME limit, the Nautilus URI rule, Dolphin `Type=Application`, Nemo `Quote=double`, the lossy single-instance path (FU-45).
- A cleared selection (`Selection` with no offer) is dropped silently by the Wayland watcher; WP-4.2 must report it.
