# Images

```sh
scripts/build-image PROFILE REPOSITORY [CHANNEL [EDGE_SNAPSHOT]]
```

`PROFILE` is `ubuntu-gnome` or `ubuntu-minimal`. `REPOSITORY` is the signed Aurora package repository the image installs from. Testing and Stable accept a URL or a local repository directory. Edge takes the extracted signed repository directory and its `edge-YYYYMMDD.N` tag. The build serves local repositories on loopback for apt. `CHANNEL` selects the installed system's Aurora feed.

## The build

The build follows `alarm-aurora` and `debian-aurora`'s `scripts/build-image` step for step:

1. Create a GPT disk image with 4096-byte sectors: 6 GiB for `ubuntu-minimal`, 16 GiB for `ubuntu-gnome`. It has a 512 MiB EFI partition, a 1 GiB ext4 `/boot` (XBOOTLDR) and a btrfs root with `root` and `home` subvolumes, compressed with `zstd:1`.
2. Bind-mount a temporary mount base onto itself and mark it `MS_PRIVATE` so image mounts never propagate into host slave mount namespaces.
3. Bootstrap Ubuntu 26.04 (`resolute`, `resolute-updates`, `resolute-security`) with `mmdebstrap --variant=important`, install a temporary `/usr/sbin/policy-rc.d` (`exit 101`) so maintainer scripts cannot start daemons inside the chroot, install Aurora's packages and the desktop, and remove `/usr/sbin/policy-rc.d`.
4. Configure the locale, accounts, units, NetworkManager, display manager, Plymouth theme, `/etc/fstab`, GRUB, initrd (`dracut`), and Stage 2 (`update-aura`).
5. Point apt at live `ports.ubuntu.com` (`resolute`, `resolute-updates`, `resolute-security`) and `https://aurorasilicon.org/ubuntu-aurora/<channel>`, clean `/var/cache/apt/archives` and `/var/lib/apt/lists`, verify systemd presets match, and run `scripts/check-basics.py --root`.
6. Run `btrfs filesystem sync` and `sync`, unmount everything cleanly, detach the loop device, and wait/assert that `losetup -j "$image"` is empty before handing off to `finalize-image`.
7. Seal the image with `aurora-platform`'s `images/finalize-image` (`ubuntu-gnome` / `ubuntu-minimal`, `ubuntu-btrfs-v1` layout). Without `AURORA_PLATFORM_SOURCE`, this uses the `aurora-firstboot` pin in `sources.json`.
8. Verify no busybox applets entered the initrd, prepare CTXR Stage 2 files when `aura` is monitor-free, verify `esp/` and `boot.img` (`e2fsck -fn` + non-empty `grub.cfg` + startup-disk-only GRUB) with `check-basics.py`, and verify the sealed `root.img` with `btrfs check --readonly` plus a read-only `check-basics.py --root` pass.
9. Pack `out/<profile>-filesystems.tar.zst` and its `.sha256`.

## Where Ubuntu 26.04 differs from `alarm-aurora` and `debian-aurora`

### Base system and apt

- `images/base.json` bootstraps Ubuntu 26.04 (`resolute`) from `http://ports.ubuntu.com/ubuntu-ports` (`resolute`, `resolute-updates`, `resolute-security`; components `main restricted universe`), verified with `/usr/share/keyrings/ubuntu-archive-keyring.gpg`. (`ports.ubuntu.com` has no dated binary snapshots.)
- The installed system writes `/etc/apt/sources.list.d/ubuntu.sources` and `/etc/apt/sources.list.d/aurora.sources` (`https://aurorasilicon.org/ubuntu-aurora/<channel>`, distribution `aurora` for Testing or `aurora-<channel>` otherwise), and removes build-time files (`aurora-build.sources`, `aurora-build.gpg`, `/etc/apt/sources.list`, `/etc/apt/apt.conf.d/99mmdebstrap`).
- `/etc/apt/preferences.d/aurora.pref` is installed with mode `0644` and pins Aurora's packages based on Ubuntu (`o=Aurora Silicon` and the signed Label) at priority `995` (above `990`, below `1000`), so Aurora's packages replace Ubuntu's of the same name without forcing downgrades. `/etc/apt/apt.conf.d/52aurora-unattended-upgrades` names Aurora's builds of Ubuntu packages, because unattended-upgrades installs from Ubuntu's archive whatever the pin says; a new rebuild needs a line there, or `check-basics.py` fails the image.
- After installation, the build verifies `alsa-ucm-conf-aurora`, `aurora-audio`, `linux-image-aurora`, and `update-aura` are installed, legacy `asahi-*`/`speakersafetyd`/`speakerguardd` packages are absent, and `libgl1-mesa-dri`, `libegl-mesa0`, and `mesa-vulkan-drivers` all come from the single Aurora Mesa build.

### Packages and desktop (`ubuntu-gnome`)

- `ubuntu-gnome` installs stock Ubuntu Desktop (`ubuntu-desktop-minimal`) with recommendations, plus `iio-sensor-proxy`, native `.deb` `firefox` (built from Debian unstable, avoiding the Snap transition), `gnome-software`, `gnome-software-plugin-flatpak`, `gnome-backgrounds`, `aurora-gnome-topbar` (keeps the top bar clear of the camera cutout and the rounded corners), `plymouth`, `plymouth-theme-aurora`, `gamemode`, and `aurora-gamemode`.
- GNOME registers the system Flathub Flatpak remote (`https://dl.flathub.org/repo/flathub.flatpakrepo`) alongside `aurora-flatpak-gl`, replaces the unseeded `snap-store_snap-store.desktop` dock entry with `org.gnome.Software.desktop`, and writes `/etc/gnome-initial-setup/vendor.conf` with `skip=apps` so first setup skips Ubuntu's snap App Center page (`snapd` remains available on the CLI).
- GNOME also ships Nano, Bash completion, rsync and `command-not-found`. The command lookup package goes in during bootstrap so the next APT update builds the suggestions database before the image loses its package lists. Only the rsync client is needed. The daemon stays off.
- Explicit exclusions in `ubuntu-gnome`: `os-prober-`, `cloud-init-`, `kdump-tools-`, `ubuntu-insights-`, `ubuntu-report-`, and `whoopsie-` (telemetry/crash-upload daemons and cloud/kdump tools not suited for Apple Silicon Mac installs; `ubuntu-insights` user units also fail on login).
- Ubuntu's `linux-firmware` already bundles the Realtek, MediaTek, Atheros, and AMD/Intel/NVIDIA GPU firmware that `debian-aurora` installs via separate `firmware-*` packages.
- `grub-efi-arm64-bin` and `grub2-common` are installed instead of `grub-efi-arm64` so package upgrades do not reinstall an unhardened GRUB core.
- `aurora-flatpak-gl` is installed automatically when present in the repository.
- Plymouth theme selection uses `update-alternatives --set default.plymouth` (Ubuntu does not ship `plymouth-set-default-theme`).

### NetworkManager wired/USB-C Ethernet

- Ubuntu's `network-manager` ships `/usr/lib/NetworkManager/conf.d/10-globally-managed-devices.conf` with `unmanaged-devices=*,except:type:wifi,except:type:gsm,except:type:cdma`, expecting Netplan to manage wired links. Because Aurora runs NetworkManager directly and disables `netplan-configure.service`, `build-image` writes an empty `/etc/NetworkManager/conf.d/10-globally-managed-devices.conf` to shadow the vendor drop-in so Ethernet and USB-C adapters are managed out of the box. `check-basics.py` fails the build if wired devices remain unmanaged.

### Locale, accounts, and GDM/Touch ID

- The default `en_US.UTF-8` locale is written to both `/etc/default/locale` (PAM) and `/etc/locale.conf` (systemd).
- A system `wheel` group is created for `aurora-firstboot`, `root` is locked, and `/etc/default/useradd` sets `SHELL=/bin/bash`.
- `aurora-system-fixes` carries a drop-in for `gnome-initial-setup-copy-worker.service` pointing `--src` at `/run/gdm3/gnome-initial-setup`, the folder where Ubuntu's GDM leaves the choices of GNOME's first setup, and overrides Ubuntu's `10_ubuntu-settings.gschema.override` with `power-button-action='suspend'` so Touch ID does not pop up a power-off dialog.

### Presets

Under systemd 259, `deb-systemd-helper` follows presets when a package is installed for the first time, and systemd's first boot enables every unit no preset names. So:

- `aurora-boot` ships `80-aurora-image.preset` (units kept off) and `81-aurora-image-enable.preset` (units kept on). The second names what Ubuntu's packages enable on a stock desktop: printing, time, AppArmor, snapd, systemd-oomd, ufw (inactive until configured), the maintenance timers, `grub2-common.service` (clears GRUB's `recordfail`; without it every later start waits 30 seconds in the menu), and `keyboard-setup`/`console-setup` (the text console's keyboard layout).
- The image build adds `disable *` only while it runs (`scripts/image-presets start`) and then replaces it with `/etc/systemd/system-preset/99-aurora-image.preset`, a list of the units the finished image leaves off. A wildcard on the installed system would keep every service installed later off.
- `check-basics.py` compares the image with Ubuntu's maintainer scripts: a unit they enable is on, or `SERVICES_OFF` names it with a reason. Services started over D-Bus (`udisks2`, `upower`, `ModemManager` and others) are listed there too.

The build applies `systemctl preset-all --preset-mode=full`, enables the image's units, and asserts before sealing (and again inside `finalize-image`) that `enable-only` presets change nothing and no unit's state disagrees with its preset.

### Initrd, GRUB, and sealed-image verification

- `dracut` builds `/boot/initrd.img-<kernel>` (without `busybox` so util-linux `lsblk` and full `awk` stay available to `aurora-initrd-root`).
- `aurora-boot` diverts `update-grub` and re-runs `aurora-harden-grub --flavor arch` after every GRUB regeneration.
- After `finalize-image`, `build-image` verifies:
  - `check-basics.py --esp ... --boot-image boot.img`: runs `e2fsck -fn` on `boot.img`, verifies `/boot/grub/grub.cfg` is present and non-empty, and verifies GRUB searches only on the startup disk;
  - `btrfs check --readonly root.img` and `check-basics.py --root` against a read-only mount of the sealed `root.img`, catching any mount/sync write loss before creating the tarball.

## Installing a local image with the installer

`scripts/installer-test-inputs` turns built images into the inputs of a local installer test build, without Aurora's catalog key:

```sh
scripts/installer-test-inputs out/ubuntu-gnome-installer /path/to/aurora-installer-inputs
```
