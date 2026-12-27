# Boot chain, kernel and platform

| alarm-aurora | Ubuntu recipe → binaries | Kind | Version |
| --- | --- | --- | --- |
| linux-aurora, linux-aurora-headers, aurora-userpages | linux-aurora → `linux-image-<release>`, `linux-headers-<release>`, `linux-image-aurora`, `linux-headers-aurora`, `aurora-userpages` | upstream (`kernel-aurora` pin) | 7.3.0-21 |
| aura | aura | upstream (`aura` pin) | 1.0.0~b23-1 |
| uboot-aurora | uboot-aurora | upstream (`uboot-aurora` pin) | 2026.07.aurora15-2 |
| update-aura | update-aura, asahi-scripts (transitional) | upstream (`asahi-alarm` tag `20261023`) | 20261023-12 |
| aurora-boot | aurora-boot | native | 20261018.12 |
| aurora-firmware | aurora-firmware | native | 20261018.4 |
| aurora-firstboot, aurora-power-budget, aurora-gamemode, aurora-secboot | aurora-platform → the same four | upstream (`aurora-firstboot` pin) | 0.1.13-12 |
| aurora-cec | aurora-cec | upstream (`aurora-cec` pin) | 0.1.13-3 |
| aurora-keyring | aurora-archive-keyring | native | 2026.12.1 |
| aurora-upgrade, aurora-stub, apfuse | aurora-stub-tools | upstream (apfs 16766a1f plus aurora-installer c3c05e2c as a component) | 0.1.0-5 |

## Deviations from `alarm-aurora`, and why

- **Kernel packaging.** Debian/Ubuntu conventions instead of Arch's single in-place package: versioned `linux-image-<release>`/`linux-headers-<release>` with `linux-image-aurora`/`linux-headers-aurora` meta packages, so upgrades install the new kernel beside the running one. The release is that of the shared build, for example `7.3.0-aurora1`. aurora-silicon/linux compiles the kernel once for every distribution (`kernel-dist.yml`); `debian/required-config` lists the options this distribution relies on. `linux-image-aurora` adds `security=apparmor`, because the shared kernel starts SELinux when nothing selects a module. Maintainer scripts run `/etc/kernel/{preinst,postinst,prerm,postrm}.d`, driving `dracut`, `update-grub`, `update-aura`, and `aurora-secboot`. Headers carry host tools and build natively (`<!cross>`).
- **Stage 2 updater.** `bootchain.py` + `bootchain_debian.py` triggered by `/etc/kernel/postinst.d/zz-aurora-update-aura` and dpkg trigger on `/usr/lib/aurora-boot` (with legacy `/usr/lib/asahi-boot`). Arms a Stage 2 trial on installed systems (`aurora-stage2-commit.service` commits after unlock) and leaves Stage 2 to the image builder when no device tree is present.
- **Initrd.** `dracut` (`91kernel-modules-aurora`, `99aurora-firmware`, `98aurora-peripherals`, `91aurora-usb4`, `91aurora-early-kms`, `91aurora-display`, `97aurora-root`), omitting `busybox` so util-linux `lsblk` and full `awk` remain available to `aurora-initrd-root`.
- **GRUB.** `grub-efi-arm64-bin` and `grub2-common` only (`grub-efi-arm64` would overwrite the hardened core image on updates). `aurora-boot` diverts `update-grub` so `aurora-harden-grub --flavor arch` runs on every GRUB regeneration, and sets `GRUB_DISABLE_OS_PROBER=true`.
- **Presets.** `80-aurora-image.preset`, `81-aurora-image-enable.preset` (including Ubuntu 26.04 core/desktop units: `polkit-agent-helper.socket`, `chrony.service`, `switcheroo-control.service`, `apparmor.service`, `snapd.*`, `cups.*`, `avahi-daemon.*`, `unattended-upgrades.service`). No `disable *` preset: the image build names the units it leaves off (`docs/images.md`).
- **aurora-platform.** Pinned `aurora-platform` includes Ubuntu `images/finalize-image` support (`aurora-platform#95`), bare-command `modprobe` in `aurora-initrd-root.service`, and partition-ID ambiguity checks.

## Hardware status & open items

- **Verified on hardware:**
  - **J713 (M4 MacBook Air):** `7.3.0-11-aurora` and `7.3.0-12-aurora` boot cleanly with 0 failed units.
  - **J813 (M5 MacBook Air):** `7.3.0-12-aurora` and `7.3.0-13-aurora` (`bca334063e77`) boot cleanly with 0 failed units; Stage 2 trial commits automatically; `apple_centauri` Wi-Fi (`wlp1s0f0`) and `btcentauri` Bluetooth (`hci0`) auto-boot on probe; `Apple M5 (G17G C0)` hardware OpenGL ES 3.2 active.

## aurora-stub-tools 0.1.0-5

The source package built on x86-64.
Staging with host-built Rust binaries preserved both Recovery scripts
and the updated Python helper byte for byte. All seven job persistence
tests passed on the staged helper. The arm64 package and a live upgrade
remain untested.
