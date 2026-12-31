# alarm-aurora parity

Every package `alarm-aurora` builds has an Ubuntu 26.04 (`resolute`) counterpart here: an Aurora build (a recipe in `packages/`), or Ubuntu's own package where `alarm-aurora` only packages what Arch Linux ARM lacks and changes nothing. Rebuild recipes start from Ubuntu 26.04 (`snapshot.ubuntu.com` in `images/base.json`), or from Debian testing/unstable (`"archive": "debian"`) where Ubuntu carries an older upstream series than Aurora requires. Status: **built** (binary packages built on Ubuntu 26.04), **ubuntu** (Ubuntu's package is used unchanged), **recipe** (retargeted, not yet rebuilt/verified for Ubuntu), **n/a** (not part of an Ubuntu image, with the reason).

## Boot chain, kernel and platform

Details and deviations: [parity/boot.md](parity/boot.md).

| alarm-aurora | Ubuntu recipe | Kind | Version | Status |
| --- | --- | --- | --- | --- |
| linux-aurora (+headers, aurora-userpages) | linux-aurora | upstream | 7.3.0-13 | built (native arm64 on M5 Air; verified on J813) |
| aura | aura | upstream | 1.0.0~b20-3 | built |
| uboot-aurora | uboot-aurora | upstream | 2026.07.aurora13-3 | built |
| update-aura (bootchain, vendor firmware) | update-aura (+ transitional asahi-scripts) | upstream | 20261023-7 | built |
| aurora-boot | aurora-boot | native | 20261018.11 | built |
| aurora-firmware | aurora-firmware | native | 20261018.3 | built |
| aurora-firstboot (+power-budget, gamemode, secboot) | aurora-platform | upstream | 0.1.13-7 | built |
| aurora-cec | aurora-cec | upstream | 0.1.13-2 | built |
| aurora-keyring | aurora-archive-keyring | native | 2026.12.1 | built (dev signing key for local builds; production Ubuntu key pending) |

## Graphics, video and x86 compatibility

| alarm-aurora | Ubuntu recipe | Kind | Version | Status |
| --- | --- | --- | --- | --- |
| mesa-aurora (+vulkan, rusticl, lavapipe) | mesa | upstream | 26.3.0~devel.202612070125.73256d5c5e0-2 | built |
| mesa-aurora-fex-guest | mesa-aurora-fex-guest | upstream | 26.3.0~devel.202612070125.73256d5c5e0-2 | built (x86-64 guest on amd64) |
| aurora-flatpak-gl | aurora-flatpak-gl | upstream | 26.3.0~devel.202612070125.73256d5c5e0-2 | built outside sbuild (optional in `build-image`) |
| libdrm | libdrm | rebuild (Debian) | 2.4.134-3+aurora1 | built |
| libva-v4l2-request-avd | libva-v4l2-request | upstream | 1.3+r12.g961df5d-1 | built |
| avd-fw | avd-fw | upstream | 0.1.aurora4-4 | built |
| fex-emu (+fex-emu-steam) | fex-emu | upstream | 2610+git202612121133.83f95809e5b-1 | built |
| aurora-steam-native (steam) | aurora-steam-native | upstream | 1:0+git202612220152.7bec4f582d9-1 | built (native arm64 CI) |
| aurora-proton | aurora-proton | native (network, native-only) | 11.9+aurora6 | built (native arm64 CI) |

## Audio and speaker safety

| alarm-aurora | Ubuntu recipe | Kind | Version | Status |
| --- | --- | --- | --- | --- |
| alsa-ucm-conf-aurora | alsa-ucm-conf-aurora | upstream | 10.aurora2-8 | built |
| aurora-audio | aurora-audio | upstream | 4.1.aurora2-10 | built |
| speakerguardd-v2 | speakerguardd-v2 | upstream | 1.0.0~alpha.2-8 | built |
| aurora-speaker-upgrade | aurora-speaker-upgrade | upstream | 0.1-11 | built |
| (asahi-alarm's speakersafetyd) | speakersafetyd | rebuild (Debian 3.0.0) | for the user opt-out only (`aurora-speaker-stack select speakersafetyd`) |
| aurora-audio-legacy-speakers | aurora-audio-legacy-speakers | upstream | for the user opt-out only |
| alsa-utils-aurora | alsa-utils | rebuild (Ubuntu) | 1.2.15.2-1ubuntu1+aurora1 | built |
| pipewire | pipewire | rebuild (Debian) | 1.6.9-2+aurora6 | built |
| wireplumber | wireplumber | rebuild (Debian) | 0.5.19-1+aurora1 | built (Ubuntu ships 0.5.13; `aurora-audio` needs >= 0.5.16) |
| lsp-plugins-lv2 | lsp-plugins | rebuild (Debian) | 1.2.37-1+aurora1 | built |
| bankstown | bankstown-lv2 | ubuntu | - | ubuntu |
| triforce-lv2 | triforce-lv2 | ubuntu | - | ubuntu |
| lzfse | lzfse | ubuntu | - | ubuntu |

## Desktops

`ubuntu-gnome` is the active desktop profile (`ubuntu-desktop-minimal`); KDE recipes are retargeted to Ubuntu 26.04 but not built into a profile yet.

| alarm-aurora | Ubuntu recipe | Kind | Version | Status |
| --- | --- | --- | --- | --- |
| mutter-aurora | mutter | rebuild (Ubuntu) | 50.1-0ubuntu2.5+aurora3 | built |
| gnome-settings-daemon-aurora | gnome-settings-daemon | rebuild (Ubuntu) | 50.0-1ubuntu1+aurora1 | built |
| gnome-control-center-aurora | gnome-control-center | rebuild (Ubuntu) | 1:50.3-0ubuntu0.2+aurora1 | built |
| gnome-control-center-aurora (trackpad helper) | aurora-trackpad-click | upstream | 0.1+git20261221.2470925-1 | recipe (installed by `ubuntu-gnome` and KDE profiles) |
| iio-sensor-proxy-aurora | iio-sensor-proxy | rebuild (Ubuntu) | 3.8-1+aurora1 | built |
| plymouth | plymouth | rebuild (Ubuntu) | 24.004.60+git20250831.4a3c171d-0ubuntu8+aurora1 | built |
| plymouth-theme-aurora | plymouth-theme-aurora | native | 2 | built |
| aurora-gnome-topbar | aurora-gnome-topbar | native | 5 | built |
| aurora-logos | aurora-logos | native | 2 | built |
| power-profiles-daemon | power-profiles-daemon | rebuild (Ubuntu) | 0.30-2+aurora2 | built |
| upower-aurora | upower | rebuild (Debian) | 1.91.5-1+aurora1 | built |
| kwin-aurora | kwin | rebuild (Ubuntu) | 4:6.6.7-0ubuntu0.1+aurora1 | recipe (no `ubuntu-kde` profile yet) |
| kinfocenter | kinfocenter | rebuild (Ubuntu) | 4:6.6.7-0ubuntu0.1+aurora1 | recipe (no `ubuntu-kde` profile yet) |
| plasma-setup | | n/a | | n/a: Plasma 6.7+ only (Ubuntu 26.04 ships 6.6.7 and no `ubuntu-kde` profile) |

## Secure Enclave, Touch ID and device services

| alarm-aurora | Ubuntu recipe | Kind | Version | Status |
| --- | --- | --- | --- | --- |
| aurora-sep | aurora-sep | native | 1.30 | built |
| aurora-sep-luks | aurora-sep-luks | upstream | 0.3.0-3 | built |
| aurora-sep-sk | aurora-sep-sk | upstream | 0.1.0-3 | built |
| aurora-fido | aurora-fido | upstream | 0.2.0-4 | built |
| aurora-touchid-rearm | aurora-touchid-rearm | upstream | 1-4 | built |
| libfprint-aurora | libfprint | upstream | 1:1.94.100-1+aurora3 | built |
| fprintd-aurora | fprintd | rebuild (Ubuntu) | 1.94.5-4+aurora1 | built |
| aurora-xart | aurora-xart | upstream | 0.2.0-3 | built |
| aurora-bless (+nvram, btsync, panel-nits) | aurora-bless | upstream | 0.4.4.aurora9-1 | built |
| aurora-diag | aurora-diag | upstream | 0.6.0-1 | built |
| aurora-upgrade (+ aurora-stub, apfuse) | aurora-stub-tools | upstream (apfs pin, aurora-installer component) | 0.1.0-2 | recipe |
| aurora-kbd-light | aurora-kbd-light | upstream | 0.1.0-4 | built |
| aurora-camera-denoise | aurora-camera-denoise | upstream | 0.1.0-7 | built |
| libinput, libinput-tools | libinput | rebuild | recipe | recipe |
| aurora-neo-platform-config | aurora-neo-platform-config | upstream | 0.1.0-3 | built |
| aurora-m5-platform-config | aurora-m5-platform-config | native | 2 | built |
| aurora-wifi-firmware | aurora-wifi-firmware | upstream | 0.3-11 | built |

## Networking, storage and applications

| alarm-aurora | Ubuntu recipe | Kind | Version | Status |
| --- | --- | --- | --- | --- |
| networkmanager-aurora | network-manager | rebuild (Ubuntu) | 1.54.3-2ubuntu3.2+aurora1 | built |
| iwd-aurora | iwd | rebuild (Ubuntu) | 3.10-1ubuntu1+aurora1 | built |
| udisks2 | udisks2 | rebuild (Ubuntu) | 2.10.91-1ubuntu2.1+aurora1 | built |
| docker | docker.io | rebuild (Ubuntu) | 28.5.2+dfsg4-5+aurora1 | built |
| firefox | firefox | rebuild (Debian unstable) | 162.0.2-1+aurora1 | built (native `.deb`, arm64) |
| gtk2 | gtk+2.0 | ubuntu | - | ubuntu |
| aurora-system-fixes | aurora-system-fixes | native | 1.17 | built |
| aurora-keep-config | | n/a | | n/a: dpkg keeps edited conffiles |
| aurora-omarchy-polkit | | n/a | | n/a: Omarchy only |
| omarchy-ane-tools | omarchy-ane-tools | upstream | 0.5.14-1 | built (binaries only may be published) |
| mil-hwx-compiler | mil-hwx-compiler | upstream | 0.3.6-1 | built (binaries only may be published) |
| omdrop-awdl | omdrop-awdl | upstream | 0.10.7-1 | built |
