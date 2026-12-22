# Developer prerequisites

Checked 2026-12-14. Input for WP-0.4c (`desktop/README.md` and the root README). Versions of Rust, Node, JDK, Gradle and the Android SDK pieces come from `docs/research/VERSION_BASELINE.md`. The package names below were each looked up in the distribution's own package index on the date shown (see Sources). A "present" result means the package name exists in that release's repository; it does not mean the whole build was run on that distribution. Only Debian 13 was run (this host).

## 1. Desktop app, Linux system packages

Primary source: the official Tauri 2 prerequisites page (S1), which lists the commands for Debian, Arch and Fedora.

| Purpose | Debian 13 "trixie" | Arch Linux | Fedora 45 (current) |
|---|---|---|---|
| WebKitGTK 4.1 | `libwebkit2gtk-4.1-dev` 2.54.3-1~deb13u1 | `webkit2gtk-4.1` 2.54.4-1 (extra, headers included) | `webkit2gtk4.1-devel` 2.54.1-2.fc45 |
| GTK 3 | `libgtk-3-dev` 3.24.49-3 (S1 does not list it; pulled in by the WebKit dev package, kept explicit because the host used it) | `gtk3` 3.24.52-2 (dependency of webkit2gtk-4.1) | `gtk3-devel` 3.24.52-7.fc45 (dependency of the WebKit devel package) |
| SVG icons | `librsvg2-dev` 2.60.0+dfsg-1+deb13u1 | `librsvg` 2.63.4-1 | `librsvg2-devel` 2.63.2-1.fc45 |
| D-Bus (build time, `tao` feature `dbus`) | `libdbus-1-dev` 1.16.6-0+deb13u1 (already pulled in by `libgtk-3-dev`) | `dbus` 1.16.6-1 (core; headers and `dbus-1.pc` are in the package; pulled in by `gtk3`) | `dbus-devel` 1.16.6-1.fc45 (already pulled in by `gtk3-devel`) |
| OpenSSL | `libssl-dev` 3.5.10-1~deb13u1 | `openssl` 4.1.1-1 (core) | `openssl-devel` 4.0.3-1.fc45 |
| xdo (global input and window helpers) | `libxdo-dev` 1:3.20160805.1-5.1 | `xdotool` 4.20260303.1-1 (provides `libxdo.so`) | `libxdo-devel` 4.20260303.1-1.fc45 |
| pkg-config | `pkg-config` 1.8.1-4 | `pkgconf` 3.0.11-1 (dependency of `base-devel`) | `pkgconf-pkg-config` 2.5.1-2.fc45 |
| Compiler and build tools | `build-essential` 12.12 | `base-devel` 1-2 (includes `file`, `pkgconf`, `gcc`, `make`) | `gcc` 16.2.1-3.fc45, `make` 4.4.1-13.fc45, `gcc-c++` 16.2.1-3.fc45, or the group "c-development" (S1) |
| Download and inspect tools | `curl`, `wget`, `file` | `curl`, `wget`, `file` | `curl`, `file`, `wget2-wget` 2.3.0-3.fc45 (the name `wget` does not exist as a package on Fedora 45; `wget2-wget` provides the command) |
| Menu integration (Arch only, listed by S1) | none | `appmenu-gtk-module` 26.11.1-1 | none |

Install commands (from S1, adjusted to the checked names):

```
Debian 13:
sudo apt update
sudo apt install pkg-config build-essential curl wget file libwebkit2gtk-4.1-dev libgtk-3-dev librsvg2-dev libdbus-1-dev libssl-dev libxdo-dev

Arch Linux:
sudo pacman -Syu
sudo pacman -S --needed webkit2gtk-4.1 base-devel curl wget file openssl appmenu-gtk-module dbus librsvg xdotool

Fedora:
sudo dnf check-update
sudo dnf install webkit2gtk4.1-devel openssl-devel curl wget2-wget file librsvg2-devel libxdo-devel gtk3-devel dbus-devel pkgconf-pkg-config gcc gcc-c++ make
```

Notes:

- Debian command: the host already built with exactly the set the coordinator listed. S1 also lists `curl`, `wget`, `file`. `curl`, `wget` and `file` are installed on this host.
- The Debian runtime packages that a built `.deb` depends on are `libwebkit2gtk-4.1-0` and `libgtk-3-0` (on trixie the package is `libgtk-3-0t64`), both added by the Tauri CLI. The tray needs no package: D-44 (revised by FU-21 and FU-24) makes the Linux tray the `tray-icon` crate with `default-features = false` and the `ksni` feature, a StatusNotifierItem over D-Bus that loads no AppIndicator library. The AppIndicator development packages (`libayatana-appindicator3-dev`, `libappindicator-gtk3`, `libappindicator-gtk3-devel`) were removed from the install commands and the table on 2026-12-15. A probe with `tray-icon` 0.28.0 in that configuration compiled on this host with no `libappindicator` and no `gtk` crate in the dependency tree.
- Fedora: for 45, the checks returned some builds from `updates-testing` (webkit2gtk4.1-devel, openssl-devel, librsvg2-devel, libxdo-devel). Names are stable across Fedora releases; the version numbers will move. Fedora 44 also has every name above (webkit2gtk4.1-devel 2.54.3-2.fc44, openssl-devel 3.5.9-1.fc44, libxdo-devel 3.20211022.1-10.fc44).
- The Tauri Debian bundle page (S3) says to build on the oldest base system that still offers WebKitGTK 4.1 (Ubuntu 22.04 or Debian 12) to avoid glibc errors for released packages. Developers building only to run locally on trixie are not affected.
- Licence note (FU-23, 2026-12-15): D-44 removes the AppIndicator libraries from every WDT package and from the build host, so no licence question remains for them. For the record: the library code of `libayatana-appindicator` and of Canonical's `libappindicator` is LGPL-2.1 or LGPL-3.0; Arch's `GPL-3.0-only` (S9) labels the whole source tree, which includes GPL-3 build files; the companions that the Tauri AppImage bundler would copy in (`libayatana-indicator3`, `libayatana-ido3`, `libdbusmenu-gtk3`) carry GPL-3 source files. Details: `docs/research/FU-19-tray-crypto-lint.md`, sections 1 and 2, and D-44.
- D-Bus development files (FU-25, checked 2026-12-15): Tauri 2.13.1 enables the `tao` feature `dbus` by default on Linux; `tao` 0.38.0 then builds the `dbus` crate 0.9.12 over `libdbus-sys` 0.2.7, which finds the library through `pkg-config` (`dbus-1.pc`; its `vendored` feature is off). So the build needs the D-Bus headers. They are already pulled in transitively on all three distributions, so the explicit package is a safeguard that costs nothing:
  - Debian 13: `libgtk-3-dev` depends on `libatk-bridge2.0-dev`, which depends on `libatspi2.0-dev`, which depends on `libdbus-1-dev` (read with `apt-cache depends` on this host; `libwebkit2gtk-4.1-dev` depends on `libgtk-3-dev`). `pkg-config --modversion dbus-1` prints 1.16.6 here.
  - Arch: there are no separate development packages; `dbus` (core) holds `usr/lib/pkgconfig/dbus-1.pc` and the headers. `gtk3` depends on `at-spi2-core`, which depends on `dbus`; `webkit2gtk-4.1` depends on `gtk3` (Arch JSON API).
  - Fedora 45: `gtk3-devel` requires `pkgconfig(atk-bridge-2.0)`, provided by `at-spi2-atk-devel`, which requires `pkgconfig(dbus-1)`, provided by `dbus-devel` 1.16.6-1.fc45 (Fedora mdapi). Not run on a Fedora machine; the dependency chain comes from package metadata, and `at-spi2-atk-devel` is in `updates-testing` at the time of the check.
- Wayland and X11: the packages above are the same for both. `libxdo` needs X11 (or XWayland) at run time. Unchecked beyond that.

### Packages for optional cross-bundling on Linux (not required for a native build)

Tauri allows NSIS installers to be cross-built from Linux (S2). That needs LLVM, LLD (`llvm-rc`) and NSIS, plus `clang` only if a dependency compiles C or C++ code. Debian 13: `nsis` 3.11-1, `lld` 1:19.0-63, `llvm` 1:19.0-63, `clang` 1:19.0-63 are available. Fedora 45: `lld` and `llvm` 23.1.1 exist, `nsis` does not exist as a package (S2 says Fedora provides only the binary). S2 calls the cross build "not tested as much". Windows installers are built on Windows for this project; treat this section as informational.

## 2. Desktop app, Windows 11

| Need | What to install | Source |
|---|---|---|
| C++ toolchain | Visual Studio Build Tools (2022 or newer) with the workload "Desktop development with C++", id `Microsoft.VisualStudio.Workload.VCTools`. Its recommended components are the "MSVC v143 - VS 2022 C++ x64/x86 build tools (Latest)" (`Microsoft.VisualStudio.Component.VC.Tools.x86.x64`) and a Windows SDK (the page lists "Windows 11 SDK (10.0.26100.3916)", `Microsoft.VisualStudio.Component.Windows11SDK.26100`) | S1, S5 |
| Rust target | The MSVC toolchain: `rustup default stable-msvc`, or choose the MSVC default host triple during the rustup installation. The repository's `desktop/rust-toolchain.toml` pins 1.100.1, which rustup installs by itself. Alternative installer: `winget install --id Rustlang.Rustup` | S1 |
| WebView2 runtime | Present already on Windows 11 (D-66: the only Windows). If missing, install the Evergreen Bootstrapper (about 2 MB) from Microsoft | S1, S6 |
| Node.js | See section 3. Needed because the frontend is Angular | S1 |
| MSI bundles | Only buildable on Windows, with WiX Toolset v3, and need the optional Windows feature VBSCRIPT. Symptom without it: "failed to run light.exe". Microsoft is deprecating VBSCRIPT | S1, S2 |
| NSIS bundles | S2 lists NSIS as buildable on Windows, Linux and macOS. S1 and S2 give no manual install step for it on Windows | S2 |

WebView2 install modes for the shipped installer (S2): downloaded bootstrapper (default), embedded bootstrapper (adds about 1.8 MB), offline installer (about 127 MB), fixed version (about 180 MB), skip.

Not checked in this session: whether the Tauri bundler downloads WiX 3 and NSIS itself on Windows. An earlier finding for R-6 (bundler 2.11.1, WiX 3.14.1) suggests it does; treat as unconfirmed until a Windows machine builds an installer.

## 3. Toolchains shared by all platforms

| Tool | Version | Notes | Source |
|---|---|---|---|
| Rust via rustup | 1.100.1 stable (channel manifest 2026-11-27), edition 2024, components `rustfmt` and `clippy`, profile minimal | `desktop/rust-toolchain.toml` pins it. The highest minimum Rust among the crates is 1.95 and Tauri 2.13.1 needs 1.92 | VERSION_BASELINE.md, S7 |
| Node.js and npm | Node 26.15.0 "Lithium" (Active LTS since 2026-10-28). Angular 22.3.3 accepts `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0`, the same range as `engines` in `desktop/frontend/package.json` | npm ships with Node. The npm version is not recorded in the baseline: unverified | VERSION_BASELINE.md |
| Tauri CLI | `@tauri-apps/cli` 2.13.1 from npm (the dev dependency) or `cargo install tauri-cli`. The command table uses `cargo tauri dev` | Which of the two the repository standardises on is not yet decided in the files read | VERSION_BASELINE.md |
| Python 3 | 3.11 or newer (the `tree-sitter` 0.27.0 wheels require Python >= 3.11; the other grammar packages need >= 3.9). Debian 13 ships 3.13.5 | `python3 -m pip install -r tools/style-gate/requirements.txt`. On Debian 13 `python3-pip` 25.1.1 and `python3-venv` 3.13.5 are separate packages. Debian protects the system Python from pip, so use a virtual environment (`python3 -m venv`) or extract the pinned wheels and set `PYTHONPATH`, as `docs/knowledge/LESSONS_LEARNED.md` records for this host | S8, `tools/style-gate/requirements.txt`, apt index on this host |
| Git | Any current version (Debian 13: 2.47.3) | Needed for `--changed` in the style gate | apt index |

The style gate requirements are nine pinned packages: `tree-sitter`, and the grammars for css, html, javascript, kotlin, rust, scss, typescript and xml.

## 4. Android

| Need | Version and detail | Source |
|---|---|---|
| JDK 21 | Runs the Gradle daemon (`android/gradle/gradle-daemon-jvm.properties`, `toolchainVersion=21`) | D-51, VERSION_BASELINE.md |
| JDK 17 | Toolchain for all modules and `jvm-peer` | D-51, VERSION_BASELINE.md |
| Auto-provisioning | CI installs both JDKs and sets `org.gradle.java.installations.auto-download=false`. Developer machines can let the foojay resolver 1.0.0 download them. The JDK that `JAVA_HOME` points to may be a different one (this host: 27) | VERSION_BASELINE.md, host check 2026-12-14 |
| Gradle | 9.8.1 through the wrapper (`./gradlew`); nothing to install | VERSION_BASELINE.md |
| SDK command-line tools | Unpacked to `<sdk>/cmdline-tools/<version>/bin/` (this host: `cmdline-tools/latest`, revision 24.0). Set `ANDROID_HOME` to the SDK directory and put `platform-tools` on the path | S10, host check |
| SDK platforms and tools | Platform `android-37.1` (compileSdk 37.1, API 37 extension level 23 on this host); Build-Tools 36.0.0; platform-tools (host: 37.0.3); emulator (host: 37.3.10) | VERSION_BASELINE.md, host check |
| System images | API 19: `system-images;android-19;default;x86` (host revision 6, tag `default`, ABI x86). API 37: `system-images;android-37.0;google_apis_playstore;x86_64`. The id format is `system-images;android-N;tag;abi` (S11) | S11, host check |
| AVDs | `WDT_API_19` (x86, 2048 MB RAM, `swiftshader_indirect` graphics) and `Medium_Phone_API_37.0` (x86_64, `google_apis_playstore`). Google deprecates `avdmanager` in favour of the Android CLI command `android emulator create`; `avdmanager create avd -n <name> -k "<image id>"` still works from the command-line tools (S11). Use `ANDROID_SERIAL` when several devices are connected | S11, CLAUDE.md |
| KVM on Linux | The emulator needs `/dev/kvm` and a CPU with Intel VT-x or AMD-V, plus EPT or RVI. It cannot run inside another virtual machine. Check with `emulator -accel-check` (expected "KVM (version N) is installed and usable") or `kvm-ok` from the Ubuntu and Debian package `cpu-checker`. On this host `/dev/kvm` is `root:kvm`, mode 660, with an ACL entry for the developer account. Official install line (Ubuntu): `sudo apt-get install qemu-kvm libvirt-daemon-system libvirt-clients bridge-utils`. Adding the account to the `kvm` group is the usual way to get access (this host uses an ACL instead) | S12, host check |
| Windows emulator acceleration | Windows Hypervisor Platform (WHPX), enabled in "Turn Windows features on or off". The Android Emulator hypervisor driver (AEHD) is sunset on 2026-12-31 | S12 |
| Metrics opt-out | `sdkmanager` also downloads the "Android CLI", which collects usage metrics. Use `--no-metrics`, or put `--no-metrics` in `~/.androidrc` (Windows `%USERPROFILE%\.androidrc`). Whether the `sdkmanager` wrapper reads that file is unverified | VERSION_BASELINE.md |

Example SDK installation (commands assembled from the ids above, not run in this session; the host's SDK was installed earlier):

```
sdkmanager --no-metrics "platform-tools" "emulator" "build-tools;36.0.0" "platforms;android-37.1" "system-images;android-19;default;x86" "system-images;android-37.0;google_apis_playstore;x86_64"
```

Debian 13 JDK packages were not looked up (Debian 13 ships OpenJDK 21 as `openjdk-21-jdk`, expected from memory; not checked). Gradle's toolchain download avoids the need.

## Open questions and unverified items

1. Whether the owner's licence policy covers system libraries. Closed by D-44: the policy covers what the project fetches, copies and ships, and the Linux tray loads no system library.
2. Fedora and Arch: package names were checked in the indexes, the build itself was not run on either. Fedora `dnf group install "c-development"` was not checked, so the table lists the compiler packages instead.
4. Windows details were taken from documentation only (the FU-46 addendum below lists the Windows 11 servicing facts). No Windows machine was used. NSIS and WiX auto-download is unconfirmed.
5. npm version and which Tauri CLI route (npm or cargo) the repository uses.
6. Whether `sdkmanager` reads `~/.androidrc`.
7. Debian package index data comes from the local apt lists (dated 2026-11-21 on this host), not from packages.debian.org, which was not fetched.
8. Fedora 45 release date (2026-11-03) comes from endoflife.date, not from the Fedora schedule page.

## Sources

All checked 2026-12-14.

- S1. Tauri 2 prerequisites: https://v2.tauri.app/start/prerequisites/
- S2. Tauri Windows installer: https://v2.tauri.app/distribute/windows-installer/
- S3. Tauri Debian bundle: https://v2.tauri.app/distribute/debian/
- S4. Debian 13 package versions: `apt-cache policy` and `dpkg -s` on this host (Debian GNU/Linux 13 trixie; lists dated 2026-11-21). Reference index: https://packages.debian.org/trixie/
- S5. Visual Studio Build Tools workload and component ids: https://learn.microsoft.com/en-us/visualstudio/install/workload-component-id-vs-build-tools (VS 2022 section read; the newer section was truncated)
- S6. WebView2 distribution (page updated 2026-10-02): https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution
- S7. Rust toolchain pin: `desktop/rust-toolchain.toml` in this repository, and VERSION_BASELINE.md
- S8. PyPI metadata for tree-sitter 0.27.0, tree-sitter-kotlin 1.1.0, tree-sitter-rust 0.24.2: https://pypi.org/pypi/tree-sitter/json
- S9. Arch package index, JSON API: https://archlinux.org/packages/search/json/ (names `webkit2gtk-4.1`, `base-devel`, `libappindicator`, `libayatana-appindicator`, `xdotool`, `appmenu-gtk-module`, `librsvg`, `gtk3`, `pkgconf`, `openssl`) and https://archlinux.org/packages/extra/x86_64/libayatana-appindicator/json/
- S10. Android command-line tools: https://developer.android.com/studio/command-line
- S11. avdmanager: https://developer.android.com/tools/avdmanager
- S12. Emulator hardware acceleration: https://developer.android.com/studio/run/emulator-acceleration
- S13. Fedora package metadata: https://mdapi.fedoraproject.org/f45/pkg/<name> and /f44/pkg/<name>; Fedora releases from https://bodhi.fedoraproject.org/releases/ (F44 and F45 current); release date from https://endoflife.date/api/fedora.json
- S14. Host SDK and AVD layout: `~/Android/Sdk` and `~/.android/avd` on this host

- S15. D-Bus build dependency (FU-25): `tao` 0.38.0 and `libdbus-sys` 0.2.7 sources in the local Cargo registry (from https://static.crates.io/crates/tao/tao-0.38.0.crate and https://static.crates.io/crates/libdbus-sys/libdbus-sys-0.2.7.crate), `apt-cache depends` on this host (Debian 13), https://archlinux.org/packages/extra/x86_64/at-spi2-core/json/ and https://archlinux.org/packages/core/x86_64/dbus/files/json/, https://mdapi.fedoraproject.org/f45/pkg/gtk3-devel, /at-spi2-atk-devel and /dbus-devel. Checked 2026-12-15.

## FU-46 addendum: Windows 11 servicing, CI images, Wayland CI compositor, Linux release floor

Checked 2026-12-22. Question source: D-66 point 1 and the D-66 research item on the glibc floor.

### Windows 11 versions serviced at a mid-2027 release (F1)

| Version | Home and Pro end of servicing | Enterprise and Education end | Serviced in mid-2027 |
|---|---|---|---|
| 24H2 | 2026-10-14 | 2027-10-13 | Enterprise and Education only |
| 25H2 | 2027-10-13 | 2028-10-11 | Yes |
| 26H1 | 2028-03-15 | 2029-03-14 | Yes, but see below |
| 26H2 (released 2026-09-29) | 2028-10-10 | 2029-10-09 | Yes |

- Proposal for the tested set at release: 25H2 and 26H2 on x64, plus 24H2 only if the owner wants to cover Enterprise and Education. 26H1 is listed with the first Snapdragon X2 devices in mind: that it is not offered to x64 PCs comes from memory and is unverified. A 27H2 would arrive around 2027-09 and would then be a third candidate.
- GitHub-hosted `windows-2025` runner: OS Version 10.0.26100 Build 34034, image 20261213.363.1 (Windows Server 2025, the 24H2 code base). It cannot test 25H2 or 26H2. The build number of 25H2 (26200) is from memory and unverified. Every Windows version check beyond the 24H2 code base is therefore by hand at H2 or on a self-provisioned machine.
- WebView2: the Evergreen runtime is present on Windows 11; the existing S6 note stands.

### Wayland compositor that CI can run headless with `ext_data_control_manager_v1` (F1)

- The `wayland.app` table (2026-12-22) lists support for: Sway 1.11, Labwc 0.20.2, KWin 6.7, Hyprland, COSMIC, river, niri and others. It lists no support for Mutter 51, Weston 15.0.1, Wayfire 0.9.0, Cage, Gamescope.
- wlroots first shipped `ext_data_control` in 0.19.0 (verified: `types/ext_data_control*` exists in tag 0.19.0, absent in 0.18.2). Current wlroots is 0.20.3 (2026-12-15). Sway needs wlroots 0.19 or newer (Sway 1.11), labwc 0.9.0 already includes the global (verified in `src/server.c` at tag 0.9.0).
- Distribution packages are too old: Ubuntu 24.04 has sway 1.9 and labwc 0.7.1; Debian 13 has sway 1.10.1, labwc 0.8.3 and wlroots 0.18.2. Debian forky and sid have sway 1.12, labwc 0.20.3 and wlroots 0.20.2.
- Recommendation: run labwc (or Sway) from a `debian:forky` container or a source build, headless with `WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1` (both variables are in wlroots `docs/env_vars.md`). Not run here: neither compositor is installed on this host. KWin on this host (6.3.6) offers only `zwlr_data_control_manager_v1` (spike S5a), so the existing `kwin_wayland --virtual` job covers the wlr path, not the ext path.

### Linux release binary built on ubuntu-24.04 against D-02's floor (F1)

- C library versions: Debian 12 glibc 2.36-9+deb12u14, Ubuntu 22.04 glibc 2.35-0ubuntu3.19, Ubuntu 24.04 glibc 2.39-0ubuntu8.13. WebKitGTK 4.1 is available on both floors: Debian 12 `webkit2gtk` 2.50.6-1~deb12u2, Ubuntu 22.04 2.50.4-0ubuntu0.22.04.1. The `ubuntu-24.04` runner image is 24.04.5 (image 20261129.29.1).
- Measured on this host: `desktop/target/release/wdt-desktop` (trixie, glibc 2.41, rustc 1.100.1) needs hard symbol versions up to GLIBC_2.34 and one weak reference, `pidfd_spawnp` (GLIBC_2.39), which does not block startup. So Rust code alone does not raise the floor above Ubuntu 22.04's 2.35.
- Risk, from memory and unverified: C dependencies compiled on glibc 2.39 with `_GNU_SOURCE` can pull `__isoc23_*` symbols (GLIBC_2.38), which would break startup on both floors; and `dpkg-shlibdeps` computes `Depends` from the build host's symbol data.
- Recommendation: build the release on the oldest floor (a `debian:12` or `ubuntu:22.04` container, as Tauri's Debian page advises, S3), or keep ubuntu-24.04 and add a gate: `objdump -T <binary> | grep -o 'GLIBC_[0-9.]*' | sort -uV | tail -1` must not exceed 2.35 for hard references, plus an install-and-start test in `debian:12` and `ubuntu:22.04` containers. No status note on D-02 is needed if the gate passes.

### Sources (FU-46)

- F1. Windows 11 Home and Pro lifecycle (page updated 2026-09-29): https://learn.microsoft.com/en-us/lifecycle/products/windows-11-home-and-pro , checked 2026-12-22
- F2. Windows 11 Enterprise and Education lifecycle (updated 2026-10-06): https://learn.microsoft.com/en-us/lifecycle/products/windows-11-enterprise-and-education , checked 2026-12-22
- F3. windows-2025 image readme: https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md , checked 2026-12-22
- F4. ext-data-control-v1 compositor table: https://wayland.app/protocols/ext-data-control-v1 , checked 2026-12-22
- F5. wlroots tags 0.18.2 and 0.19.0 and `docs/env_vars.md`: https://gitlab.freedesktop.org/wlroots/wlroots , checked 2026-12-22; labwc tag 0.9.0: https://github.com/labwc/labwc
- F6. Package versions: https://sources.debian.org/api/src/ (glibc, webkit2gtk, sway, labwc, wlroots) and https://api.launchpad.net/1.0/ubuntu (glibc, webkit2gtk, sway, labwc), checked 2026-12-22
- F7. Ubuntu 24.04 runner image: https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md , checked 2026-12-22
