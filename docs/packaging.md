# Packaging

Every Aurora package for Ubuntu 26.04 (`resolute`) is a recipe in `packages/<name>/`. `scripts/recipe.py prepare <name> <dir>` turns a recipe into a Debian-format source package (`.dsc`), and `scripts/build-package [--cross] <name>...` builds it with `sbuild` in a clean Ubuntu 26.04 (`resolute`) build root configured by `images/base.json`. Binary packages land in `out/packages/` (or `$AURORA_PACKAGES_DIR`), and later builds in the same run resolve build dependencies from there.

## recipe.json

```json
{
  "source": "iio-sensor-proxy",
  "version": "3.8-1+aurora1",
  "kind": "rebuild",
  "debian": {"source": "iio-sensor-proxy", "version": "3.8-1"},
  "changes": "What this Aurora build changes, for debian/changelog.",
  "alarm": ["iio-sensor-proxy-aurora"]
}
```

| Key | Meaning |
| --- | --- |
| `source` | Source package name. A rebuild keeps the base distro's source name so its binary packages replace the stock packages. |
| `version` | Full package version. A rebuild is the base version plus `+auroraN`; a native package has no revision; everything else has one. |
| `kind` | `upstream`, `native` or `rebuild` (below). |
| `upstream` | For `upstream`: `{"pin": "<sources.json key>"}` (the GitHub archive of the pinned commit, checked against its sha256), `{"url": "...", "sha256": "..."}` for a release tarball, or `{"git": "<sources.json key>", "submodules": true}` when the archive lacks submodules. |
| `debian` | For `rebuild`: the source package and version the build starts from (key name kept from `debian-aurora`). By default (`archive` omitted), `recipe.py` fetches from Ubuntu 26.04 (`snapshot.ubuntu.com` in `images/base.json`). Set `"archive": "debian"` to pull from `snapshot.debian.org` when Ubuntu carries an older upstream series than Aurora requires (currently `libdrm`, `pipewire`, `wireplumber`, `upower`, `lsp-plugins`, `speakersafetyd`, and `firefox` with `"suite": "unstable"`), with an optional `"snapshot": "YYYYMMDDTHHMMSSZ"` timestamp. The build root always stays Ubuntu 26.04 (`resolute`), so every build dependency must resolve there. |
| `patch_bundle` | Optional for a rebuild. Supply an HTTPS archive `url`, `sha256` and `directory` relative to its top-level directory. Numbered `*.patch` files there follow base packaging patches in filename order, before any local patches. Only the selected patches enter the source package. |
| `changes` | Required. One line per changelog bullet. |
| `network` | `true` only when the build itself fetches a pinned toolchain or vendored dependencies (rustup, cargo, Go modules), as the matching `alarm-aurora` recipe does. Default `false`. |
| `cross` | `false` when the package cannot be cross-built; `build-package --cross` then refuses it. |
| `build_on` | `amd64` for a package that contains x86-64 code (the FEX guest layer): it builds on an amd64 machine with `--cross`. Default `arm64`. |
| `alarm` | The `alarm-aurora` packages this recipe stands in for (`docs/alarm-parity.md`). |
| `notes` | Free text for reviewers. |

## Kinds

**upstream**: a pinned upstream source and this repository's complete `debian/` directory (debhelper compat 13, `Rules-Requires-Root: no`). The source tree's own `debian/`, if any, is replaced. Source format `3.0 (quilt)`; upstream changes go in `debian/patches/`.

**native**: everything in the recipe directory except `recipe.json` is the source, which must contain `debian/`. Source format `3.0 (native)`. Use it for configuration, scripts and assets that live only in this repository.

**rebuild**: Ubuntu's (or Debian's, when `"archive": "debian"`) own source package with Aurora's changes. Patches to the upstream source go in `patches/*.patch` (applied in name order after the distro's series, as `aurora-<name>`). Packaging changes go in `packaging.patch`, applied with `patch -p1` to the unpacked tree before the build.

`debian/changelog` is generated from `version` and `changes` (prepended to the distro's changelog for a rebuild). Do not commit one.

## Conventions

- Maintainer: `Aurora Silicon <noreply@aurorasilicon.org>`.
- Install paths follow Debian/Ubuntu (merged `/usr`, `/usr/lib/<triplet>` for libraries), not Arch. Files that `alarm-aurora` installs under `/usr/share/licenses` go in `debian/copyright`.
- A package that replaces a distro package of a different name declares `Provides`, `Conflicts` and `Replaces` for it, with a version in `Provides` when anything depends on a version.
- Units are enabled by debhelper (`dh_installsystemd`) only when Aurora's preset enables them; everything else is installed disabled (`dh_installsystemd --no-enable`); `aurora-speaker-upgrade.service` is enabled, because `speakerguardd` v2 is the only speaker protection. Presets in `aurora-boot` record the same decisions, and the image build fails if a first boot would change a unit.
- Hardware safety values come from the machine. Speaker output stays off unless a protection daemon holds it; no package may enable speakers another way. `speakerguardd` v2 is the protection; no install gets `speakersafetyd` or an Asahi speaker graph: only the user's own `aurora-speaker-stack select speakersafetyd` installs them (`docs/parity/audio.md`).
- No Apple code, firmware or tuning values, and no private keys, in this repository.
- Packages are `arm64` (or `all`). The x86-64 FEX guest libraries are the one exception and say so in their recipe.
- Build-Depends must resolve in a cross build too. A build tool that runs during the build carries `:native` when its `Multi-Arch` field is `allowed`, `same` or absent; a `Multi-Arch: foreign` tool must not (`dpkg-checkbuilddeps` rejects `:native` on it; `apt-cache show <pkg>` shows the field). Never list the target C compiler (`gcc`).

## Building

```sh
scripts/build-package alsa-ucm-conf-aurora              # native arm64, or emulated with qemu-user-binfmt
scripts/build-package --cross linux-aurora mesa         # on amd64, with cross toolchain
```

The build root is created once per suite/snapshot/architecture with `mmdebstrap --variant=buildd` and kept in `cache/`. Builds are unprivileged (`sbuild`'s `unshare` backend) and have no network unless the recipe sets `"network": true`.
