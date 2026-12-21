# Spike S5, Windows half (WP-0.S5b)

Question: what does WP-5.1 (Windows shell) need for the classic context menu entries, Send To, path hand-over and the optional sparse package on Windows 11 x64 (D-66)? Throw-away code, its own Cargo project (`[workspace]` in `Cargo.toml`), not a member of `desktop/`.

Host of the work (2026-12-21): Debian 13 with Rust 1.100.1. There is no Windows machine, so nothing here ran on Windows. Cell states: M measured here (Linux unit tests), D from documentation or source reading only, CI-W could be measured on a hosted Windows runner later, H2 needs the owner's Windows 11 at checkpoint H2.

## Commands

```
cd spikes/S5/desktop/windows
cargo test && cargo clippy --all-targets -- -D warnings && cargo fmt --check
cargo check --target x86_64-pc-windows-msvc --all-targets
```

The target check passes. `check` does not link, so the Windows-only test `rejects_an_unpaired_surrogate_as_unreadable_and_keeps_the_rest` compiles but has not run. The only dependency is `thiserror` 2.0.21, which builds for the target.

## Entry artifacts

- `artifacts/shell_entries.nsh` (UTF-8 with byte order mark, which NSIS needs for the Cyrillic labels): macros `WdtShellEntriesInstall` and `WdtShellEntriesUninstall`, to be called from `NSIS_HOOK_POSTINSTALL` and `NSIS_HOOK_PREUNINSTALL` in the file named by `bundle.windows.nsis.installerHooks` ([Tauri](https://v2.tauri.app/distribute/windows-installer/): hooks run after copying files and before removing them).
- `artifacts/context_menu.reg`: the same registry values with an example install folder, for reading. `tests/entry_artifacts.rs` parses both files and asserts that they write the same 11 values, that every command is `"<exe>" send -- "%1"` or `"%V"`, and that the uninstall macro deletes exactly the written keys.
- Send To line: `CreateShortCut "$SENDTO\Wireless Data Transmission.lnk" "$INSTDIR\wdt-desktop.exe" "send --" "$INSTDIR\wdt-desktop.exe" 0`, removed with `Delete "$SENDTO\Wireless Data Transmission.lnk"`. NSIS syntax: `CreateShortCut link.lnk target [parameters [icon [index ...]]]` ([NSIS reference](https://nsis.sourceforge.io/Docs/Chapter4.html)). The file name is the menu label.
- Label language: the macro reads `$LANGUAGE` (1033, 1049, 1058) and stores "Send with WDT", "Отправить через WDT" or "Надіслати через WDT" in `$0`, so it does not depend on where `LangString` is defined in the Tauri template. D: not compiled with `makensis` (not installed).

## Matrix 1: context menu verbs

| Check | State | Evidence |
|---|---|---|
| Per-user verbs under `HKCU\Software\Classes\<class>\shell\<verb>\command`, default value of `<verb>` is the label | D | [Verbs and File Associations](https://learn.microsoft.com/en-us/previous-versions/bb776883(v=vs.85)): "For a per-user registration, substitute HKEY_CURRENT_USER\Software\Classes for HKEY_CLASSES_ROOT"; [Creating Shortcut Menu Handlers](https://learn.microsoft.com/en-us/windows/win32/shell/context-menu-handlers) shows `shell\<verb>\command` with `%1` |
| Classes `*` (files), `Directory` (folders), `Directory\Background` (folder background, command with `%V`) | D for `*` and `Directory`; H2 for the background key and for `%V` | The fetched Microsoft pages show `*` and `Directory` but not `Directory\Background` or `%V`; both come from OS_INTEGRATION.md and the brief |
| `Icon` value `"<exe>",0` | H2 | The static verb page says an icon can be associated with a command, without naming the value |
| Windows 11 shows classic verbs only under "Show more options" (Shift+F10) | D | [Windows blog, 2021-07-19](https://blogs.windows.com/windowsdeveloper/2021/07/19/extending-the-context-menu-and-share-dialog-in-windows-11/): the old menu loads "as-is", no commands removed |
| Several selected items: the entry disappears above a limit | D | [Verb selection model](https://learn.microsoft.com/en-us/windows/win32/shell/how-to-employ-the-verb-selection-model): without `MultiSelectModel` a command line verb is `Document`, limit 15 items; `Player` allows 100 for legacy verbs; above the limit "the verb fails to appear". The artifacts set `Player` on `*` and `Directory` |
| Several selected items: one process per item (the D-67 merge window joins them) | D from a secondary source only, H2 to measure | [codegenes article](https://www.codegenes.net/blog/how-to-pass-in-multiple-file-folder-paths-via-a-right-click-event-verb-to-an-executable/): Windows "run[s] the verb once per item" with `%1`. No Microsoft page states it; the Microsoft pages say only that command line verbs are "not useful for invoking verbs on multiple items". Whether `Player` changes it is open |
| Command line length for a verb | D, conflicting | [Choosing a static verb](https://learn.microsoft.com/en-us/windows/win32/shell/shortcut-choose-method): `CreateProcess` verbs are "limited to 2000 characters"; [CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw): 32,767 characters including the terminating null. With one path per process neither matters; a path longer than about 2000 characters is H2 |
| Trailing backslash hazard | D, H2 | [Parsing C command-line arguments](https://learn.microsoft.com/en-us/cpp/c-language/parsing-c-command-line-arguments?view=msvc-170): a backslash before a closing quote escapes it, so `"C:\"` gives `C:"` and swallows the next arguments. `%V` of a drive root background is `C:\`. Candidate fix to test: `"%V\."` (gives `C:\\.` and `D:\a\b\.`). `%1` of a folder has no trailing backslash |

What WP-5.1 takes from this: keep `Player` and `%1`; the entry is absent for more than 100 selected items, so the user guide names the limit and Send To (below) and the sparse package (no limit with a COM verb, same table) are the alternatives.

## Matrix 2: Send To

| Check | State | Evidence |
|---|---|---|
| Shortcut in `%APPDATA%\Microsoft\Windows\SendTo` (`$SENDTO` in NSIS) starts `wdt-desktop.exe send --` and Explorer appends the selected paths | D | [Raymond Chen](https://devblogs.microsoft.com/oldnewthing/20170403-00/?p=95885): "Send To simulates a drop on the shortcut", parameters in the Target are kept. The same article does not mention several files |
| All paths arrive in one call | H2 | OS_INTEGRATION.md says so, but no Microsoft page found says it. A search result (devblogs comment, not fetched) says each item is "a separate command line argument" |
| Maximum | D, conflicting | 32,767 UTF-16 units for `CreateProcessW` (page above); the static verb page says 2000 for verbs. H2: select 400 files with 100 character names and count the launches and arguments. If Explorer splits, the merge window joins the parts |
| How Explorer quotes the appended paths (spaces, `&`, `^`, `%`) | H2 | The parser takes already split arguments, so any quoting that follows the C rules works |
| In the Windows 11 modern menu | D: no | Send To is part of the classic menu ("Show more options") |
| Entry removed on uninstall, renamed on language change | D | The shortcut is created by the installer only; a language change in settings must delete and recreate it (Rules for every integration) |

## Matrix 3: argument parser (`src/send_request.rs`, `src/file_location.rs`)

| Check | State | Evidence |
|---|---|---|
| `send -- <location>...`, argument 0 is the executable | M | 20 unit tests: spaces, Cyrillic and Japanese names, 5000 locations in order, names starting with dashes after `--`, `file:///C:/a%20b` decoding, `file://localhost/D:/x`, relative names joined to the working folder |
| Refusals | M | Other schemes (`smb`, `sftp`, `trash`, `recent`, `mailto`) give reason `NotLocal` with the original text; a drive letter is never a scheme (`C://x` is a path); malformed escapes, a decoded NUL, bytes that are not UTF-8, an empty argument and a `file:` URI with no drive give `NameCouldNotBeRead`; rejected entries stay in place in the list |
| Missing `send`, missing `--`, no location | M | Errors `NotASendRequest`, `MissingEndOfFlags`, `NoLocationOffered`; arguments without `send` select nothing (D-67 point 1) |
| Input that is not text | M on Linux with invalid UTF-8; the Windows test with `OsString::from_wide([.., 0xD800, ..])` compiles for the target and has not run, CI-W | `OsStr::to_str` returns `None` for both cases, so one code path serves both systems; the lossy text is kept for the send flow |
| `file://host/share/x` | M | Becomes `\\host\share\x`; the Linux half refuses other hosts because a Linux path cannot express them. Decision for WP-5.1 |
| Not done (WP-5.1 and WP-5.2) | | Existence, readability and canonicalization (reasons "not found" and "not readable"), a name that contains U+FFFD, `\foo` and `C:foo` forms (joined like relative names, then fail the existence check), the merge window |

## Matrix 4: hand-over to the running instance

Read, not changed: `tauri-plugin-single-instance` 2.5.5 (the version in `desktop/Cargo.lock`), `src/platform_impl/windows.rs`.

| Check | State | Evidence |
|---|---|---|
| Mechanism | D | A named mutex `<identifier>-sim` (identifier `com.revik.wdt`, plus `_<version>` when the `semver` feature is on) and a hidden window found with `FindWindowW`, polled 40 times at 25 ms (lines 101 and 106). The second launch sends `WM_COPYDATA` (`dwData` 1543, line 133) with the working folder and every argument, NUL separated, through `SendMessageTimeoutW` with 10,000 ms (line 37), then `std::process::exit(0)` (line 160). `WM_COPYDATA` data must hold no pointers ([Microsoft](https://learn.microsoft.com/en-us/windows/win32/dataxchg/wm-copydata)) |
| Unpaired surrogates survive | D: no | The sender builds a Rust `String` with `arg.to_string_lossy()` (line 128), and the working folder the same way (line 124). Each unpaired surrogate becomes U+FFFD before the message is sent. The receiver adds `String::from_utf8_lossy` (line 217) and calls the callback with `Vec<String>` (line 224) |
| What survives | D | Every valid Unicode path of any length, and `file://` URIs. Argument 0 (the executable) comes first |
| Failure is silent | D | A timeout or a missing window only logs a warning (lines 148 and 154), then the second process exits: the request is lost |
| Real Tauri app receives it | H2 or CI-W | Needs a Windows build |
| Elevated first instance with a normal second instance | H2 | Not covered by any page read; test once |

What WP-5.1 must do: parse the first launch from `std::env::args_os()` with `SendRequest`; for a hand-over, drop the first argument, take the same path through the same parser with the forwarded working folder, and treat a forwarded name that holds U+FFFD and does not exist as `NameCouldNotBeRead` (D-67). Explorer supplies names that it can show, so a name with an unpaired surrogate is rare; no side channel is proposed. The callback must return fast: `SendMessageTimeoutW` blocks the second process, and the first instance's UI thread runs the callback (`run_callback`, line 224), so the merge window must only record the request and return.

## Matrix 5: sparse package (optional, Phase 5, whole row D and later H2)

Needed, from [Add a File Explorer context menu command](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/integrate-packaged-app-with-file-explorer) and [Grant package identity](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/grant-identity-to-nonpackaged-apps):

- A native DLL with a COM class implementing `IExplorerCommand` (title, icon, state, `Invoke` receiving the `IShellItemArray`), built for x64. Its code would start `wdt-desktop.exe send --` with the item paths. This is shell extension code and needs `unsafe`, so it is a separate FFI crate (WP-5.1 decides).
- Manifest `AppxManifest.xml`: `Identity` (`Publisher` equal to the certificate subject), `uap10:AllowExternalContent` true, `TargetDeviceFamily` `MinVersion` 10.0.19041.0 (10.0.26100.0 for Windows 11 24H2 only), capabilities `runFullTrust` and `unvirtualizedResources`, `Application` with `uap10:TrustLevel="mediumIL"` and `uap10:RuntimeBehavior="win32App"`, a `windows.comServer` extension with `com:SurrogateServer` and `com:Class` (CLSID, DLL path, `ThreadingModel="STA"`), and a `windows.fileExplorerContextMenus` extension with `desktop5:ItemType` for `*`, `Directory` and `Directory\Background`, each with a `desktop5:Verb` carrying the CLSID.
- The app's own manifest holds an `msix` element (`packageName`, `publisher`, `applicationId`) that matches the package.
- Tools: `MakeAppx.exe pack /o /d <folder> /nv /p <file>.msix`, `SignTool.exe sign /fd SHA256 /a /f <pfx> /p <password> <file>.msix` (Windows SDK). Registration in the installer: `Add-AppxPackage -Path <msix> -ExternalLocation <install folder>`, removal with `Get-AppxPackage <name> | Remove-AppxPackage`.
- Signing: a development certificate is created with the Microsoft packaging guide, its public `.cer` is imported into `Cert:\CurrentUser\TrustedPeople` (otherwise error 0x800B0109), the private key stays out of the repository. Release builds need a production certificate (signing: D-29).
- After install Explorer may need a restart or a new sign-in before the entry shows. A modern entry gives no 15 or 100 item limit for a COM verb ([table](https://learn.microsoft.com/en-us/windows/win32/shell/how-to-employ-the-verb-selection-model)).

H2 later: everything above, on a real Windows 11 with a development certificate.

## Known gaps

`makensis` never ran; the registry layout never ran on Windows; the 15 and 100 item limits, one process per item, Send To in one call and its length limit, `%V` at a drive root, `Icon`, UIPI and a per-machine install (where the installer's HKCU is the administrator's, not the user's: use the current-user install mode of D-48) are open. A Windows runner job (`windows-latest`, lane E) could turn these D cells into CI-W: run `cargo test` for this crate with the surrogate test, `makensis` on `shell_entries.nsh`, `reg import` of the `.reg` file followed by `reg query`, and a script that starts `wdt-desktop.exe send --` through `ShellExecute` with 20 paths. It cannot show Explorer's menu or Send To behaviour; those stay H2.

## Take over

WP-5.1: `SendRequest` and `file_location` (with the lossy rule), the three artifacts adapted to the real install folder and `${MAINBINARYNAME}`, the label per language, the hook macros, and the H2 list above. WP-5.2: the merge window and the shared handler.
