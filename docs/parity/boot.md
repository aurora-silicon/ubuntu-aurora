# Boot chain, kernel and platform

| alarm-aurora | Ubuntu recipe → binaries | Kind | Version |
| --- | --- | --- | --- |
| linux-aurora, linux-aurora-headers, aurora-userpages | linux-aurora → `linux-image-<release>`, `linux-headers-<release>`, `linux-image-aurora`, `linux-headers-aurora`, `aurora-userpages` | upstream (`kernel-aurora` pin) | 7.3.0-21 |
| aura | aura | upstream (`aura` pin) | 1.0.0~b23-1 |
| uboot-aurora | uboot-aurora | upstream (`uboot-aurora` pin) | 2026.07.aurora15-2 |
| update-aura | update-aura, asahi-scripts (transitional) | upstream (`asahi-alarm` tag `20261023`) | 20261023-12 |
| aurora-boot | aurora-boot | native | 20261018.12 |
| aurora-firmware | aurora-firmware | native | 20261018.4 |
| aurora-firstboot, aurora-power-budget, aurora-gamemode, aurora-secboot, aurora-attestation-client, aurora-attestation-verifier | aurora-platform → the same six | upstream (`aurora-firstboot` pin) | 0.1.13-28 |
| aurora-cec | aurora-cec | upstream (`aurora-cec` pin) | 0.1.13-3 |
| aurora-keyring | aurora-archive-keyring | native | 2026.12.1 |
| aurora-upgrade, aurora-stub, apfuse | aurora-stub-tools | upstream (apfs 16766a1f plus aurora-installer 6b6126d4 as a component) | 0.1.0-4 |

## aurora-platform 0.1.13-28

The fourth patch carries [aurora-platform#197](https://github.com/aurora-silicon/aurora-platform/pull/197).
If the keyboard layout changes during an initrd rebuild, first boot checks
the layout again and rebuilds up to three times. That keeps the disk
password prompt in sync with the last layout chosen during setup.
The first-boot pin stays at `a4a7b2d39fff`.

On Ubuntu 26.04, `dpkg-buildpackage -A` built all six packages on
emulated arm64. All 20 keyboard tests passed on the extracted first-boot
script. Revision 27 had seven failures in the same suite. A physical
first boot remains untested.

## aurora-platform 0.1.13-27

The first-boot pin at `a4a7b2d39fff` adds aurora-platform#227, the
backport of #226. When disk encryption resumes after a power cut, the
converter uses the C locale for the one cryptsetup command whose error
text it checks. This lets it recognize a repair request even on systems
with translated messages. Other errors still stop setup.

On Ubuntu 26.04, `dpkg-buildpackage -A` built all six packages on
amd64 and emulated arm64. Eight mocked recovery and SEP tests passed on the
extracted scripts. Three of them failed on revision 26 with simulated
translated diagnostics. A physical first boot remains untested.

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
