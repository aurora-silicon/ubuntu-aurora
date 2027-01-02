# ubuntu-aurora

Ubuntu 26.04 (`resolute`) packages and images for Aurora Linux on Apple Silicon Macs: derived from [debian-aurora](https://github.com/aurora-silicon/debian-aurora) and mirroring [alarm-aurora](https://github.com/aurora-silicon/alarm-aurora) package for package and image step for step. It produces GNOME (`ubuntu-gnome`, stock Ubuntu Desktop + Aurora stack) and minimal (`ubuntu-minimal`) images (`ubuntu-btrfs-v1` layout) through the same contract as the other Aurora distribution producers for the native [Aurora installer](https://github.com/aurora-silicon/aurora-installer).

> **Not part of Aurora Beta 1.** Aurora, based on Ubuntu 26.04, cannot be installed by users yet. The installer lists it only in Developer mode ([aurora-installer#538](https://github.com/aurora-silicon/aurora-installer/pull/538)), and `aurora-distributions` publishes no Ubuntu catalog, so the installer has no Ubuntu image to offer. To install Aurora today, use Fedora, Arch Linux ARM, Debian, NixOS or Omarchy from the [Aurora installer](https://github.com/aurora-silicon/aurora-installer).

## Development status

This repository is in active bring-up and not yet published through `aurora-distributions` or hardware-qualified across the fleet:

- `ubuntu-gnome`, built locally and installed with Aurora Installer (Developer mode), has been booted with 0 failed units on:
  - **MacBook Air (M4, J713)** (`7.3.0-11-aurora`, `7.3.0-12-aurora`: Bluetooth scan, GPU, Touch ID, display, audio, sleep verified).
  - **MacBook Air (M5, J813)** (`7.3.0-12-aurora`, `7.3.0-13-aurora`: LUKS encryption + Stage 2 trial commit, `apple_centauri` Wi-Fi auto-boot + scan, `btcentauri` Bluetooth auto-attach, `Apple M5 (G17G C0)` hardware OpenGL ES 3.2, `s2idle [deep]`).
- Upstream prerequisites already merged:
  - [aurora-platform#95](https://github.com/aurora-silicon/aurora-platform/pull/95): `ubuntu-gnome` and `ubuntu-minimal` sealing (`ubuntu-btrfs-v1`) and mount isolation in `images/finalize-image` (included in the current `sources.json` pin).
  - [aurora-installer#538](https://github.com/aurora-silicon/aurora-installer/pull/538): `"Aurora, based on Ubuntu 26.04"` Developer-mode support and payload/catalog tooling.
  - Shared Aurora APT archive signing key (`EC1D8379B48ADD58D5C8A74E52BF31CC0019FCFE`) provisioned in the `testing-signing` environment (`packages/aurora-archive-keyring/keys/aurora-ubuntu-archive.asc`), matching `debian-aurora`.
- Published for development: signed CI package builds, the signed Testing apt repository (`testing-20261219.10` at `https://aurorasilicon.org/ubuntu-aurora/testing`), and signed `ubuntu-gnome` / `ubuntu-minimal` image builds and installer payloads (19 December 2026 pre-releases).
- Still needed for official publication:
  - adding `ubuntu-gnome` and `ubuntu-minimal` catalog publication in `aurora-distributions`;
  - hardware qualification across the fleet.
- Package parity against `alarm-aurora` is tracked in [docs/alarm-parity.md](docs/alarm-parity.md), with per-group notes in `docs/parity/`.

## Layout

| Path | What |
| --- | --- |
| `packages/<name>/` | One recipe per Debian-format source package ([docs/packaging.md](docs/packaging.md)) |
| `images/base.json` | Ubuntu 26.04 (`resolute`) pockets, `snapshot.ubuntu.com` source pin, and Debian testing fallback snapshot |
| `sources.json` | Pinned upstream revisions (kernel, Mesa, aura, u-boot, aurora-platform, etc.) |
| `scripts/recipe.py` | Turns a recipe into a source package (`.dsc`); `check` validates every recipe |
| `scripts/build-package` | Builds recipes with `sbuild` in a clean Ubuntu 26.04 build root |
| `scripts/sign-repository.py` | Assembles, signs and verifies the apt repository of a channel ([below](#the-apt-repository)); `--refresh` re-signs a snapshot's `Release` file |
| `scripts/check-repository.py` | Checks a snapshot passes before serving it for a channel or building an image from it |
| `scripts/stage-channels.py` | Chooses the snapshot each channel serves for `deploy-pages.yml` |
| `scripts/build-image` | Builds, verifies and seals an `ubuntu-gnome` or `ubuntu-minimal` image ([docs/images.md](docs/images.md)) |
| `scripts/check-basics.py` | Checks every image must pass before and after sealing |
| `scripts/test` | Runs every unit test and `recipe.py check` |

## Building packages

On an Ubuntu 26.04 (`resolute`) host with `mmdebstrap`, `sbuild`, `uidmap`, `dpkg-dev`, `apt-utils`, `git`, `python3`, `ubuntu-keyring` and `debian-archive-keyring`, as a user with subordinate user and group IDs (`/etc/subuid`, `/etc/subgid`):

```sh
python3 scripts/recipe.py check
scripts/build-package --cross alsa-ucm-conf-aurora      # amd64 host: cross toolchain
scripts/build-package --cross libfprint fprintd         # fprintd builds against the libfprint just built
scripts/build-package linux-aurora                      # native arm64 (produces image, headers, userpages)
```

`--cross` is the fast path on an amd64 host; recipes with `"cross": false` build only natively (on arm64, or emulated with `qemu-user-binfmt` without `--cross`). Builds are unprivileged and have no network unless the recipe sets `"network": true`. Binary packages go to `out/packages/` (or `$AURORA_PACKAGES_DIR`), and later builds resolve their build dependencies from there. For large native builds like `linux-aurora`, ensure `TMPDIR` points to disk storage with >16 GiB free rather than a small `tmpfs`.

## Building an image

An image needs a disposable, privileged, native arm64 builder (an Ubuntu 26.04 machine or VM; the build loop-mounts the image and runs as root) with `mmdebstrap`, `btrfs-progs`, `dosfstools`, `e2fsprogs`, `fdisk`, `udev`, `gnupg`, `gpgv`, `curl`, `zstd`, `ubuntu-keyring` and `python3`. It installs from a signed Aurora package repository. For a local image, sign one with a development key:

```sh
scripts/dev-signing-key            # once: a local key; its public half goes to packages/aurora-archive-keyring/keys/development.asc
scripts/build-package aurora-archive-keyring linux-aurora ...   # every package the profile installs, native on arm64
GNUPGHOME=$PWD/cache/dev-signing/gnupg \
  python3 scripts/sign-repository.py --packages out/packages --output out/repository --channel testing
sudo AURORA_ARCHIVE_KEY=$PWD/packages/aurora-archive-keyring/keys/development.asc \
  scripts/build-image ubuntu-gnome out/repository testing
```

- `scripts/dev-signing-key` keeps the key in `cache/dev-signing/gnupg`. The development key is never committed, and an image built with it is for local testing only: `sign-repository.py --production` refuses a keyring package that carries it.
- `AURORA_ARCHIVE_KEY` is the key `build-image` checks the repository with. It defaults to `packages/aurora-archive-keyring/keys/aurora-ubuntu-archive.asc`.
- The repository may also be an `https://` URL.
- The result is `out/ubuntu-gnome-filesystems.tar.zst` (with its `.sha256`) and `out/ubuntu-gnome-installer/`, the files the installer writes.

## Image basics

`scripts/build-image` runs `scripts/check-basics.py` on the finished root before unmounting, and again on the sealed `boot.img`, `esp/`, and read-only mounted `root.img` (plus `btrfs check --readonly root.img`) after `finalize-image`. The build fails unless the image has:

- a generated UTF-8 default locale in `/etc/default/locale` and `/etc/locale.conf`, with no global Mesa driver override;
- its desktop's terminal with a launcher, and GNOME's backgrounds and default picture;
- Aurora's icons and About logo;
- NetworkManager enabled, with GNOME Settings installed and Ubuntu's `10-globally-managed-devices.conf` overridden so wired/USB-C Ethernet is managed;
- logind's lid-close suspend in place and sleep not masked;
- the Touch ID policy:
  - `sudo`, `sudo -i` and polkit offer a fingerprint and still reach the password;
  - the lock screen (`gdm-fingerprint`) offers a fingerprint;
  - the login screen (`gdm-password`), the console login, `su` and ssh ask for the password;
  - a short power-button press suspends or is ignored, and a long press powers off;
- no ssh unit enabled and no unit file or drop-in marked executable;
- clean apt configuration following `https://aurorasilicon.org/ubuntu-aurora/<channel>` with `o=Aurora Silicon`, based on Ubuntu, pinned above 990 and below 1000, `Check-Valid-Until` enabled, and no leftover build-time files (`aurora-build.sources`, `aurora-build.gpg`, `99mmdebstrap`, `/usr/sbin/policy-rc.d`, or cached `/var/cache/apt/archives/*.deb`);
- a clean ext4 `boot.img` (`e2fsck -fn`) with a non-empty `/boot/grub/grub.cfg` and GRUB confined to finding `/boot` by filesystem UUID on the startup disk only.

## The apt repository

Each channel is designed to be served at `https://aurorasilicon.org/ubuntu-aurora/<channel>` from a signed snapshot release (`<channel>-YYYYMMDD.N`), with component `main` (`arm64` and `all`) and its own distribution: `aurora` for Testing and `aurora-<channel>` for Stable and Edge. Channel staging, monotonic `Aurora-Snapshot-Date` checks, and 7-day `Valid-Until` refreshes follow the same contract as `debian-aurora`. Only Testing is served today.

## CI

`.github/workflows/` drives `checks.yml`, `packages.yml`, `deploy-pages.yml`, `images.yml`, and `publish-payload.yml` for `aurora-silicon/ubuntu-aurora`. While the repository variable `AUTO_DEPLOY_TESTING` is `false`, a push to main only builds packages; a manual `packages.yml` run signs and publishes them.

## Contributing

[AGENTS.md](AGENTS.md) has the conventions for contributors, human or agent. Run `scripts/test` before opening a pull request.
