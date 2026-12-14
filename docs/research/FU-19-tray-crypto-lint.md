# FU-19: tray licences, Tauri bundler, snow resolver, crypto crates, detekt rule

All facts checked on 2026-12-14 on this host (Debian 13, Rust 1.100.1, KDE Plasma, Xephyr for the X11 tests). Sources are listed at the end. Version rows for the crates are in `VERSION_BASELINE.md` ([S42], [S43]).

## 1. Tray library licences

| Project | Library code | Build, test, packaging files | Source |
|---|---|---|---|
| libayatana-appindicator 0.5.94 (Debian 13) and upstream main | `src/app-indicator.c`, `.h` and the enum-type templates: "either or both" of LGPL-3.0 and LGPL-2.1 (Debian: `LGPL-2.1 or LGPL-3`). Copyright 2009 Canonical, 2022-2023 Robert Tari | most files `GPL-3 or LGPL-2.1 or LGPL-3`; `debian/*` and two Mono binding files GPL-3; `cmake/FindVala.cmake` BSD-2-Clause; `cmake/FindGObjectIntrospection.cmake` BSD-3-Clause | [L1], [L2] |
| libayatana-appindicator 0.6.0 in Fedora | `GPL-3.0-only AND LGPL-3.0-only AND (LGPL-3.0-only OR LGPL-2.1-only)` | | [L3] |
| libappindicator (Canonical, Launchpad) 0.4.92 in the last Debian that shipped it (buster) | `src/app-indicator.*`, `src/app-indicator-enum-types.*`, `bindings/python/*`: LGPL-2.1 | `Files: *`: GPL-3 | [L4] |
| libappindicator 12.10.1 in Fedora | `LGPL-2.0 AND LGPL-3.0` (Callaway tag `LGPLv2`) | | [L3] |
| Arch (both packages) | the package field says `GPL-3.0-only` | | [L5] |

Conclusion. The library code of both projects is LGPL (2.1 or 3, the recipient chooses). Arch's `GPL-3.0-only` is the packager's summary of the whole source tree, which includes GPL-3 build and packaging files. I trust the source headers and the Debian copyright file, because they are per-file and written by the people who read the code; Arch's field is a single value for the tree. The Arch field is therefore not evidence that the linked library is GPL. This supersedes the "Arch says GPL-3.0-only" flag in `DEVELOPER_PREREQUISITES.md` and `DESKTOP_STARTUP.md`.

Where the dependent libraries stand (checked inside the AppImage built below, Debian 13 packages):

| Library in the AppImage | Licence of the code (Debian copyright file) |
|---|---|
| libayatana-appindicator3.so.1 | LGPL-2.1 or LGPL-3 |
| libayatana-indicator3.so.7 (0.9.4) | GPL-3 for the source files listed (`src/indicator-ng.c` and others) |
| libayatana-ido3-0.4.so.0 | mixed: GPL-3 for most files, LGPL-2+ for `idotimeline`, LGPL-2.1 or LGPL-3 for `idoscalemenuitem` |
| libdbusmenu-glib.so.4, libdbusmenu-gtk3.so.4 | `Files: *` GPL-3; `libdbusmenu-glib/*` LGPL-2.1 or LGPL-3 (the Debian file lists no separate entry for the gtk3 directory, so the GTK part falls under the GPL-3 default) |

Consequence: the AppIndicator library is LGPL, but its dependency chain in the AppImage carries GPL-3 source files (`libayatana-indicator3`, `libayatana-ido3`). D-44 allows only LGPL libraries inside the AppImage. Anything GPL-3 that the Tauri CLI copies in would fall outside that rule. The architect must decide (see section 7). The Debian packages are shared objects loaded at run time; the project does not link them at build time, and its own code stays Apache-2.0 or MIT.

## 2. Tauri 2.13.1 bundler

Versions: `tauri-cli` 2.13.1, `tauri-bundler` 2.11.1, `tauri-utils` 2.11.1. A real deb, rpm and AppImage were built from a probe app with `cargo tauri build --debug --bundles deb,rpm,appimage` ([T1], [T2]).

Fields in `bundle.linux`:

| Format | Required dependencies | Recommended (weak) dependencies |
|---|---|---|
| deb | `bundle.linux.deb.depends` writes `Depends:` | `bundle.linux.deb.recommends` writes `Recommends:` (also `provides`, `conflicts`, `replaces`, `section`, `priority`, `files`, maintainer scripts) |
| rpm | `bundle.linux.rpm.depends` writes `Requires` | `bundle.linux.rpm.recommends` writes a weak `Recommends` dependency (also `provides`, `conflicts`, `obsoletes`) |
| pacman | `depends` | `optdepends`; the bundler hardcodes `libappindicator-gtk3: tray icon support` there |

Automatic dependencies. The CLI (not the bundler crate) adds dependencies in `tauri_config_to_bundle_settings` in `tauri-cli` `src/interface/rust.rs`. When the `tray-icon` feature is enabled it asks `pkg-config` for `ayatana-appindicator3-0.1` first and `appindicator3-0.1` second, and adds this:

| Format | Added when Ayatana is found | Added otherwise |
|---|---|---|
| deb `Depends` | `libayatana-appindicator3-1` | `libappindicator3-1` |
| rpm `Requires` | `libayatana-appindicator3.so.1()(64bit)` | `libappindicator3.so.1()(64bit)` |
| pacman `depends` | `libayatana-appindicator` | `libappindicator-gtk3` |

It always adds `libwebkit2gtk-4.1-0` and `libgtk-3-0` (deb), `libwebkit2gtk-4.1.so.0` and `libgtk-3.so.0` (rpm), `webkit2gtk-4.1` and `gtk3` (pacman). If no indicator library is found, the CLI panics with "Can't detect any appindicator library". `TAURI_LINUX_AYATANA_APPINDICATOR=true` forces the Ayatana choice.

Observed in the probe build (tray-icon feature on, both fields set in the config):
- deb: `Depends: libwebkit2gtk-4.1-0, libgtk-3-0t64, libayatana-appindicator3-1, libwebkit2gtk-4.1-0, libgtk-3-0` and `Recommends: libayatana-appindicator3-1`. The tray library is in `Depends` as well as `Recommends`, because the CLI always adds it. Our own config entries and the automatic ones are concatenated without removing duplicates.
- rpm: contains the requires `libayatana-appindicator3.so.1()(64bit)`, `libgtk-3.so.0()(64bit)`, `libwebkit2gtk-4.1.so.0()(64bit)`, `webkit2gtk4.1`, and the weak dependency `libayatana-appindicator-gtk3` (read from the package strings; `rpm` is not installed on this host, so the tag type was not checked with `rpm -qp`).
- The CLI adds the tray dependency to `Depends` whenever the Cargo feature `tray-icon` is on. There is no config switch to turn that off. To get a recommended-only dependency, the project would have to disable the Tauri feature `tray-icon` and build the tray itself, or post-process the package. Not tested.

AppImage. `tauri-bundler` `src/bundle/linux/appimage/linuxdeploy.rs` copies the three WebKit helpers (`WebKitNetworkProcess`, `WebKitWebProcess`, `libwebkit2gtkinjectedbundle.so`) and runs linuxdeploy (build 07333c6) with the `gtk` plugin, plus `gstreamer` when `bundleMediaFramework` is true. In addition, the CLI inserts the AppIndicator library into `appimage.files` as `/usr/lib/<name>` whenever `tray-icon` is on. Result of the real build: `usr/lib/libayatana-appindicator3.so.1` is in the AppDir, together with `libayatana-indicator3.so.7`, `libayatana-ido3-0.4.so.0`, `libdbusmenu-glib.so.4`, `libdbusmenu-gtk3.so.4` and the typelibs `AyatanaAppIndicator3-0.1` and `AyatanaIdo3-0.4`. 140 libraries in all, about 143 MiB for the debug AppImage. So the AppIndicator library is among the copied libraries; my earlier guess (that it would not be) was wrong.

## 3. Tray behaviour when the AppIndicator library is missing at run time

`tray-icon` 0.27.0 (feature `libappindicator`, default) calls `libappindicator-sys` 0.10.0, which opens the library with `libloading` at the first tray use. It tries `libayatana-appindicator3.so.1`, `libappindicator3.so.1`, then (feature `backcompat`, on in our tree) the unsuffixed `.so` names. If every name fails it panics: "Failed to load ayatana-appindicator3 or appindicator3 dynamic library".

Scratch test (Tauri 2.13.1, a `LD_PRELOAD` shim that makes `dlopen` fail for names containing "appindicator", Xephyr, `GDK_BACKEND=x11`):

| Case | Result |
|---|---|
| Library present | tray created |
| Library blocked, default backend | the process panics at `TrayIconBuilder::build` and exits with code 101 |
| Library blocked, call inside `std::panic::catch_unwind` | panic caught, the window opens, the page loads |
| Library blocked, Tauri feature `linux-ksni` | no `dlopen` attempt; tray created; the item registered with KDE's `org.kde.StatusNotifierWatcher` |

The probe binary has no `DT_NEEDED` entry for any indicator library (`readelf -d`), so the app starts without it. The failure is a run-time panic only when the tray is built. Design rule for WDT: create the tray inside `catch_unwind` (or check for the library first) and continue without a tray, or use `linux-ksni`. `linux-ksni` pulls `ksni` 0.3.9 (Unlicense, Rust 1.80), a licence that D-44 does not list. Not tested: GNOME with and without the AppIndicator shell extension, a real Wayland session, and the ksni backend on anything but KDE.

## 4. `snow` 0.10.3 custom resolver

Release 0.10.3 (2026-12-01), `Apache-2.0 OR MIT`, Rust 1.87, edition 2024 ([S42]).

```text
Builder::with_resolver(params: NoiseParams, resolver: BoxedCryptoResolver) -> Builder
pub type BoxedCryptoResolver = Box<dyn CryptoResolver + Send>

trait CryptoResolver: Send + Sync {
    fn resolve_rng(&self) -> Option<Box<dyn Random>>;
    fn resolve_dh(&self, choice: &DHChoice) -> Option<Box<dyn Dh>>;
    fn resolve_hash(&self, choice: &HashChoice) -> Option<Box<dyn Hash>>;
    fn resolve_cipher(&self, choice: &CipherChoice) -> Option<Box<dyn Cipher>>;
}

trait Dh: Send + Sync {
    fn name(&self) -> &'static str;
    fn pub_len(&self) -> usize;
    fn priv_len(&self) -> usize;
    fn set(&mut self, privkey: &[u8]);
    fn generate(&mut self, rng: &mut dyn Random) -> Result<(), snow::Error>;
    fn pubkey(&self) -> &[u8];
    fn privkey(&self) -> &[u8];
    fn dh(&self, pubkey: &[u8], out: &mut [u8]) -> Result<(), snow::Error>;
    fn dh_len(&self) -> usize;
}
```

The error type is `snow::Error`, `#[non_exhaustive]`, `PartialEq`. The variant for a failed agreement is `Error::Dh` ("Diffie-Hellman agreement failed"); it carries no payload, so a wrapper cannot attach a cause. `DefaultResolver` and `FallbackResolver::new(preferred, fallback)` are public. The handshake calls `dh.dh(&key, &mut out)?` in `handshakestate.rs`, so an `Err` aborts the handshake before the result is mixed in.

Default X25519 (`Dh25519::dh` in `resolvers/default.rs`): asserts `pubkey.len() >= 32`, then `MontgomeryPoint::mul_clamped`. It checks neither canonical encoding nor an all-zero result. This matches D-06's statement that snow does not do it.

Answer: yes, a resolver can wrap the default X25519 and add both D-06 rule 1 checks. Two details matter:
- `pubkey` and `out` are not 32 bytes. snow passes buffers of `MAXDHLEN` (65, or 56 without the p256 feature). The wrapper must read `pubkey[..32]` and test `out[..dh_len()]`. A first version that demanded `pubkey.len() == 32` failed every handshake with `Error::Input`.
- `Error::Dh` is one variant, so D-06's two failure kinds (`nonCanonicalKey`, `lowOrderKey`) need a side channel. The prototype stores the cause in a shared `Arc<AtomicU8>` that the session reads after the handshake call fails.

Prototype (scratch crate, `snow = "=0.10.3"`, 4 tests pass: honest XX handshake completes; a non-canonical ephemeral key and an all-zero ephemeral key each make the responder fail at the `ee` token with `Err(Dh)` and the matching cause; the default resolver accepts the all-zero key). Core of the wrapper, without comments:

```rust
fn dh(&self, pubkey: &[u8], out: &mut [u8]) -> Result<(), Error> {
    let key: &[u8; 32] = pubkey
        .get(..32)
        .and_then(|head| head.try_into().ok())
        .ok_or(Error::Input)?;
    if !is_canonical(key) {
        self.failure.store(FAILURE_NON_CANONICAL_KEY, Ordering::SeqCst);
        return Err(Error::Dh);
    }
    self.inner.dh(pubkey, out)?;
    if is_all_zero(&out[..self.inner.dh_len()]) {
        self.failure.store(FAILURE_LOW_ORDER_KEY, Ordering::SeqCst);
        return Err(Error::Dh);
    }
    Ok(())
}
```

`is_canonical` clears bit 255 and compares the little-endian value with p = 2^255 - 19 using `less` and `equal` accumulators (no early exit); `is_all_zero` ORs the bytes. The scratch crate is in the researcher's scratchpad and is not in the repository. If the work package wants it, an engineer writes it with the project's naming rules.

## 5. Crates

Rows are in `VERSION_BASELINE.md`. Summary, checked 2026-12-14: `hkdf` 0.13.0 (MIT OR Apache-2.0), `sha2` 0.11.3, `subtle` 2.6.1 (BSD-3-Clause), `zeroize` 1.9.2 (feature `derive`). Build check: `hkdf` 0.13.0 with `sha2` 0.11.3, `subtle` 2.6.1 and `zeroize` 1.9.2 compile together, and `Hkdf::<Sha256>` reproduces RFC 5869 test case 1 (42 bytes, compared with `ct_eq`). `snow` brings its own hashes, so these crates are for the project's own key derivation (D-06). The dalek crates (`curve25519-dalek` 5.1.0, `x25519-dalek` 3.0.0) and `subtle` are BSD-3-Clause, so the D-44 crate allow list must include BSD-3-Clause (D-06 note N13 already says so).

## 6. detekt 2.0.0-alpha.8 `ForbiddenMethodCall`

Rule source and docs: [D1], [D2]. Tested in a scratch Gradle project with the plugin `dev.detekt` 2.0.0-alpha.8 and Kotlin 2.5.0, using the same `detekt { }` block as `android/build-logic/src/main/kotlin/wdt.static-analysis.gradle.kts`.

Configuration (the key is `style.ForbiddenMethodCall`; the rule is inactive by default; `methods` replaces the default list, which holds `kotlin.io.print`, `kotlin.io.println`, the two `BigDecimal.<init>` forms and `kotlin.system.measureTimeMillis`):

```yaml
style:
  ForbiddenMethodCall:
    active: true
    methods:
      - value: 'java.security.SecureRandom.<init>(kotlin.ByteArray)'
        reason: 'reason text'
      - value: 'java.security.SecureRandom.setSeed(kotlin.ByteArray)'
        reason: 'reason text'
      - value: 'java.security.SecureRandom.setSeed(kotlin.Long)'
        reason: 'reason text'
      - value: 'java.security.SecureRandom.getInstance(kotlin.String)'
        reason: 'reason text'
      - value: 'java.security.SecureRandom.getInstance(kotlin.String, kotlin.String)'
        reason: 'reason text'
      - value: 'java.util.Random.<init>'
        reason: 'reason text'
```

Syntax rules from the rule's documentation: a name without parentheses matches every overload; with parentheses it matches that exact parameter list; constructors use `<init>`; extension receivers count as the first parameter; type arguments are dropped; varargs are written `vararg String`; companion methods go through `Companion`; function-type parameters are `kotlin.Function{N}`. The rule text also shows a constructor written as `java.time.LocalDate(java.time.Clock)`; only the `<init>` form was tested here.

Test result: seven forbidden calls were reported, each with its own message, line and column, for example `The method java.security.SecureRandom.<init>(kotlin.ByteArray) has been forbidden: ...`. They were the constructor with bytes, both `setSeed` overloads, both `getInstance` overloads, `java.util.Random.<init>` and `kotlin.io.println`. The calls that were not listed (`SecureRandom()` with no argument and `SecureRandom.getInstanceStrong()`) were not reported, as intended.

Type resolution. The rule needs it (`RequiresAnalysisApi`, listed under "requires type resolution" in the docs [D2]). In the scratch project, `./gradlew detekt` and `detektMainSourceSet` reported no `ForbiddenMethodCall` finding (only `MagicNumber`, which needs no type resolution). `./gradlew detektMain` reported all seven `ForbiddenMethodCall` findings plus the `MagicNumber` one (8 issues).

Our Gradle setup. `wdt.static-analysis` applies `dev.detekt` with `buildUponDefaultConfig`, `config` = `android/config/detekt/detekt.yml`, `source = src`. In the real project, `:core:eventstream:tasks --all` lists `detekt`, `detektMain`, `detektTest`, `detektMainSourceSet`, `detektTest...` and baseline tasks; `:app` lists per-variant tasks such as `detektLegacyDebug` and `detektBaselineLegacyDebug`. But `:core:eventstream:check --dry-run` and `:app:check --dry-run` schedule only the plain `detekt` task, and the CLAUDE.md command `./gradlew lint detekt ktlintCheck ...` runs the same plain task. The plain `detekt` task does not use type resolution, so a `ForbiddenMethodCall` rule added to `detekt.yml` would be silently skipped by the commands in CLAUDE.md and by `check`. It would fire only when someone runs `detektMain`, `detektTest` or a variant task. Type resolution is therefore available in the setup but not enabled for the gate. Fix, for the devops engineer: add `detektMain` and `detektTest` (and the `detekt<Variant>` tasks on Android modules) as dependencies of `check`, and change the command table in CLAUDE.md. Not changed by me.

## 7. Open questions for the architect

1. D-44 allows only LGPL libraries inside the AppImage. The AppIndicator chain copied by the Tauri CLI includes GPL-3 code (`libayatana-indicator3`, `libayatana-ido3`, `libdbusmenu-gtk3`). Options: do not ship the tray library in the AppImage (build without `tray-icon`, or use `linux-ksni`); accept GPL-3 shared objects as separate replaceable files; or drop the AppImage tray.
2. `ksni` is Unlicense; add it to the allow list or avoid `linux-ksni`.
3. The CLI adds the tray library to deb `Depends` automatically, so "recommended only" needs a different route (section 2).
4. D-35 or the gate tasks: add the type-resolution detekt tasks to `check` (section 6).

## Not checked

- The rpm weak-dependency type (no `rpm` tool on this host).
- GNOME tray behaviour, Wayland tray behaviour, Windows (the AppIndicator library is Linux only).
- Whether `libdbusmenu-gtk3` is GPL-3 in every distribution (only the Debian 13 copyright file was read).
- Running the AppImage on a machine that lacks the library (the AppImage carries it).

## Sources

- [L1] Debian 13 copyright files, read from the installed packages on this host: `/usr/share/doc/libayatana-appindicator3-1/copyright` (0.5.94-1), the extracted AppDir copyright files of `libayatana-indicator3-7` (0.9.4-1), `libayatana-ido3-0.4-0`, `libdbusmenu-glib4`, `libdbusmenu-gtk3-4`.
- [L2] https://github.com/AyatanaIndicators/libayatana-appindicator (`src/app-indicator.c` and `.h` headers, `COPYING`, `COPYING.GPL.3`, `COPYING.LGPL.2.1`), 2026-12-14.
- [L3] Fedora spec files for libayatana-appindicator 0.6.0 and libappindicator 12.10.1, 2026-12-14.
- [L4] https://sources.debian.org/src/libappindicator/0.4.92-7/debian/copyright/ and https://launchpad.net/libappindicator, 2026-12-14.
- [L5] Arch Linux package JSON API (`libayatana-appindicator` 0.6.1, `libappindicator` 12.10.1), 2026-12-14.
- [T1] https://static.crates.io/crates/tauri-cli/tauri-cli-2.13.1.crate (`src/interface/rust.rs`) and https://static.crates.io/crates/tauri-bundler/tauri-bundler-2.11.1.crate (`src/bundle/linux/appimage/linuxdeploy.rs`, `deb.rs`, `rpm.rs`, `pacman.rs`), read 2026-12-14.
- [T2] Tauri configuration reference, `bundle.linux`: https://v2.tauri.app/reference/config/ ; `tauri-utils` 2.11.1 `config.rs`, 2026-12-14.
- [T3] https://static.crates.io/crates/tray-icon/tray-icon-0.27.0.crate, `libappindicator-sys` 0.10.0 and `libappindicator` 0.10.0 sources, 2026-12-14.
- [S42], [S43] in `VERSION_BASELINE.md`.
- [D1] https://raw.githubusercontent.com/detekt/detekt/v2.0.0-alpha.8/detekt-rules-style/src/main/kotlin/dev/detekt/rules/style/ForbiddenMethodCall.kt, 2026-12-14.
- [D2] https://detekt.dev/docs/next/rules/style#forbiddenmethodcall, 2026-12-14.
