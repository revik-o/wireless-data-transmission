Superseded by D-72, kept for the record.

# Arch Linux packaging for D-63

Checked 2026-12-15. Question source: D-63 point 5 in `docs/architecture/DECISIONS.md`.

## Summary

| Question | Answer | Confidence |
|---|---|---|
| (a) Tauri pacman target | Yes. `tauri-bundler` 2.11.1 (pinned exactly by `tauri-cli` 2.13.1) has a `pacman` package type. It writes a `.tar.gz` of the deb's data tree, a `PKGBUILD` and a `.SRCINFO`. It has no hardcoded `optdepends`. | high (source read) |
| (a) Simpler than repackaging the deb? | Partly. It removes the deb-unpacking code, but its source is a tarball it generates, not the deb, and the checksum is SHA-512, not SHA-256. See "Conflicts with D-63". | medium |
| (b) Arch names | `webkit2gtk-4.1` and `gtk3`. The deb declares `libwebkit2gtk-4.1-0` and `libgtk-3-0`. | high |
| (c) Container on ubuntu runners | Container jobs and `docker run` work on `ubuntu-latest` with default options. Not run in this session. `makepkg` refuses root. | medium |
| (d) Versions | namcap 3.6.0-3 (extra, updated 2026-01-10). pacman 7.1.0.r9.g54d9411-4 (core, updated 2026-11-10). | high |

## (a) Tauri pacman bundle target

- `tauri-cli` 2.13.1 (crates.io, 2026-12-12) depends on `tauri-bundler = "=2.11.1"` (crates.io, 2026-12-12). Both read from the published `.crate` files.
- `tauri-bundler` 2.11.1 `src/bundle.rs` dispatches `PackageType::Pacman` to `linux/pacman.rs`; the type name is `pacman` (`src/bundle/settings.rs`, "Possible values are deb, ios, msi, app, rpm, appimage, pacman, dmg, updater"). So `cargo tauri build --bundles pacman` is a valid target.
- Output under `target/release/bundle/pacman/`: `<product>_<version>_x86_64.tar.gz` (the deb data tree: binary, desktop file, icons, custom files, license under `/usr/share/licenses/<pkgname>/`), `PKGBUILD`, `.SRCINFO`, optional `.install` and `.changelog`.
- Generated PKGBUILD shape: `options=('!strip' '!debug')`, `source_x86_64=(<archive>)`, `sha512sums_x86_64=(<sha512 of the archive>)`, and `package() { cp -a "$srcdir/data/." "$pkgdir/"; }`. It compiles nothing.
- Configuration under `bundle.linux.pacman`: `pkgname`, `pkgrel`, `epoch`, `maintainer`, `depends`, `optdepends`, `provides`, `conflicts`, `replaces`, `files`, `desktopTemplate`, `install`, `changelog`, `source`. Default `pkgname` is kebab-cased product name plus `-bin`, which also adds `provides` and `conflicts` for the name without `-bin`. Set `pkgname` explicitly.
- `tauri-cli` 2.13.1 `src/interface/rust.rs` lines 1383 to 1444: it always pushes `webkit2gtk-4.1` and `gtk3` into pacman `depends`. It adds `libayatana-appindicator` or `libappindicator-gtk3` to `depends` only when the Tauri `tray-icon` feature is enabled. WDT uses the `tray-icon` crate with `ksni` (D-44), so that branch does not run.
- `optdepends` comes only from `bundle.linux.pacman.optdepends`, default empty. The string `libappindicator-gtk3: tray icon support` occurs only inside the bundler's unit test (`pacman.rs` line 522, in `#[cfg(test)]`). I found no hardcoded `optdepends` in 2.11.1 or in `tauri-cli` 2.13.1.
- The generated PKGBUILD writes a `# Maintainer:` comment when a maintainer or authors exist. If the maintainer is empty and `authors` is unset, the line is omitted. The file is a build output, not committed source, but the style gate must not scan it.
- The Tauri distribution page (https://v2.tauri.app/distribute/) lists deb, rpm, AppImage, Snap, Flatpak and an AUR guide; it does not mention a pacman bundle target. The source is the primary evidence.

## (b) Package names

| deb `Depends` (written by `tauri-cli` 2.13.1) | Arch package | Version in Arch, 2026-12-15 |
|---|---|---|
| `libwebkit2gtk-4.1-0` | `webkit2gtk-4.1` (extra) | 2.54.5-1, updated 2026-12-14 |
| `libgtk-3-0` | `gtk3` (extra) | 3.24.52, updated 2026-10-07 |

- The deb control file writes `Depends:` from `settings.deb().depends` (`debian.rs`), which holds exactly those two names plus anything set in `bundle.linux.deb.depends` and the tray libraries when the Tauri tray feature is on.
- `webkit2gtk-4.1` itself depends on `gtk3`, `libsoup3`, `glib2` and others, so `gtk3` is redundant but harmless. Keep both: the binary links GTK directly (namcap behaviour not checked).
- Not checked: other dependencies in our `tauri.conf.json`, which does not exist yet. Re-read the generated deb control file in WP-0.5.

## (c) Container on GitHub ubuntu runners

- GitHub documents job containers (`jobs.<id>.container`) on `ubuntu-latest`; options go through `container.options`, and `--network` and `--entrypoint` are not supported. The default shell inside a container job is `sh`, so set `shell: bash`. (https://docs.github.com/en/actions/using-jobs/running-jobs-in-a-container, read 2026-12-15.) The page does not say whether privileges are needed; the default `docker create` is unprivileged, and I did not run a workflow.
- The Docker Hub `archlinux` page: tags `latest`, `base`, `base-devel`, `base-<date>`; `amd64` only; the image strips the pacman lsign key, so run `pacman-key --init` and then `pacman-key --populate archlinux` and `pacman -Syu` first. (https://hub.docker.com/_/archlinux, read 2026-12-15.)
- `makepkg` must not run as root: `scripts/makepkg.sh.in` line 1122 exits with "Running makepkg as root is not allowed" when `EUID == 0` (https://gitlab.archlinux.org/pacman/pacman/-/raw/master/scripts/makepkg.sh.in). Container jobs run as root by default, so create a user (`useradd -m builder`), give it passwordless sudo for `makepkg -s`/`-i` (pacman needs root to install), and run `makepkg` as `builder`. `pacman -U`, `pacman -R` and `namcap` can run as root or as `builder`.
- `base-devel` is needed for `makepkg` (fakeroot, binutils, and others); `namcap` is a separate package.
- Unverified: that the specific Ubuntu runner kernel permits everything the Arch tools need (for example `fakeroot` in a container). Widely done, but I found no first-party statement.

## (d) Versions

- namcap 3.6.0-3, repo `extra`, built 2025-12-14, updated 2026-01-10 (https://archlinux.org/packages/search/json/?name=namcap).
- pacman 7.1.0.r9.g54d9411-4, repo `core`, updated 2026-11-10 (https://archlinux.org/packages/search/json/?name=pacman&repo=Core). `makepkg` ships in this package.

## Conflicts with D-63

1. D-63 context says the bundler "hardcodes `libappindicator-gtk3` in `optdepends`". In `tauri-bundler` 2.11.1 and `tauri-cli` 2.13.1 it does not; `optdepends` is empty unless configured, and the tray library is added to `depends` only with the Tauri `tray-icon` feature, which WDT does not use. FU-19 may have read a test fixture. Trust: the published sources.
2. D-63 point 5 says Tauri's target, if free of the AppIndicator `optdepends`, replaces the hand-written file. It qualifies, but with differences from D-63 point 2:
   - the source is a Tauri-made `.tar.gz`, not the release deb, so there is no deb-pinned SHA-256; the checksum is SHA-512 of that tarball;
   - the tarball is a second release artifact that must be attached next to the `PKGBUILD`, and the generated `source` is the local file name unless `bundle.linux.pacman.source` is set to the release URL;
   - the file is generated, not kept in `desktop/packaging/arch/`; one build per artifact type (D-29) still holds because it packages the same binary build, but the tarball is a repack of the build tree, not of the tested deb;
   - the `# Maintainer:` comment is generated when a maintainer or authors are set.
   Owner decision needed: (i) use Tauri's pacman target (less code, SHA-512, extra tarball), or (ii) keep the hand-written PKGBUILD over the deb as D-63 says (SHA-256, exactly the tested deb).
3. No other conflict. The two dependency names, the container test and `makepkg -si` all hold.

## Recommended PKGBUILD outline (text only, for option ii)

```
pkgname=<deb package name, check it is free in repos and AUR>
pkgver=<release version, '-' replaced by '_'>
pkgrel=1
pkgdesc=<short description>
arch=('x86_64')
url=<project URL>
license=('Apache-2.0')   # or MIT, whichever the project uses
depends=('webkit2gtk-4.1' 'gtk3')
options=('!strip' '!debug')
source=("${pkgname}_${pkgver}_amd64.deb::<release URL of the deb>")
sha256sums=('<written by the release workflow>')
noextract=("${pkgname}_${pkgver}_amd64.deb")

package() {
  bsdtar -xOf "$srcdir/<deb file>" data.tar.gz | bsdtar -xf - -C "$pkgdir"
}
```

- The deb is an `ar` archive; `data.tar.*` may be gz, xz or zst (tauri-bundler's deb compression is configurable, default gzip, `DebCompression`). Use `bsdtar -xf <deb> -C <tmp> 'data.tar.*'` and extract that, so the compression does not matter.
- Delete anything outside the file list in D-63 point 2 if the deb carries extras; keep `usr/share/licenses` out unless the license file is shipped.
- Test sequence in the `archlinux` container: `pacman -Syu --noconfirm base-devel namcap sudo`, create `builder`, `makepkg -s` as `builder`, `namcap PKGBUILD *.pkg.tar.zst`, `pacman -U --noconfirm`, `ldd /usr/bin/<binary>`, `pacman -R --noconfirm <pkgname>`, then list the package's former files.

## Sources

All checked 2026-12-15.

- S1. tauri-bundler 2.11.1 crate source, `src/bundle/linux/pacman.rs`, `bundle.rs`, `settings.rs`, `linux/debian.rs`: https://static.crates.io/crates/tauri-bundler/tauri-bundler-2.11.1.crate (version list: https://crates.io/api/v1/crates/tauri-bundler)
- S2. tauri-cli 2.13.1 crate source, `Cargo.toml` and `src/interface/rust.rs`: https://static.crates.io/crates/tauri-cli/tauri-cli-2.13.1.crate
- S3. Tauri distribution overview: https://v2.tauri.app/distribute/
- S4. Arch package search API: https://archlinux.org/packages/search/json/?name=namcap, `...?name=pacman&repo=Core`, `...?name=gtk3`, `...?name=webkit2gtk-4.1`
- S5. makepkg root check: https://gitlab.archlinux.org/pacman/pacman/-/raw/master/scripts/makepkg.sh.in
- S6. Docker Hub archlinux image: https://hub.docker.com/_/archlinux
- S7. GitHub Actions job containers: https://docs.github.com/en/actions/using-jobs/running-jobs-in-a-container
