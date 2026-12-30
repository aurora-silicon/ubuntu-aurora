# Aurora Proton for native ARM64 Steam on Ubuntu

`aurora-proton` ships rebuilt ARM64X `ntdll.dll`, ARM64 `ntdll.so`, `winepulse.so`, `win32u.so` and `wineserver`, the matching
Aurora FEX Wine libraries (`libarm64ecfex.{dll,so}` and `libwow64fex.{dll,so}`)
built purely from the pinned `fex-emu` fork sources, ARM64X `d3d12.dll` and
`d3d12core.dll` built from vkd3d-proton with Aurora's Borealis patches, patched
ARM64X and 32-bit x86 (`i386-windows`) DXVK built from `aurora-silicon/dxvk`, the attributed LGPL SVE/SME signal-record guard, licences and pinned GE-Proton11-9
metadata. It rebuilds `ntdll.dll`, `ntdll.so`, `winepulse.so`, `win32u.so` and `wineserver` after GE's complete
Wine-Staging and Wine patch preparation (including the `win32u` Vulkan VR
extension NULL-`getenv` guard from `aurora-steam-native`), and builds the FEX Wine DLL + Unix
library pairs from FEX `5e6559c6aaba`, matching `fex-emu`. The host
`fex-emu` package has its own pin, because Proton loads these libraries inside
Wine instead of using the host emulator.

Both halves of ntdll use the same prepared Wine tree. The Unix patches
cover alert futexes, adaptive spin, syscall dispatch, virtual queries,
aborted uninterrupted sections, win32u message-poll yield, shared unaligned
image sections and Wine lock/sync contention fixes. Sustained explicit
`NtYieldExecution` calls back off on Linux ARM64 while internal wait yields
retain their original behavior. The PE patches add EL0 counter reads,
GE-Proton11-9 fast wakeups, unwind caching and ARM64EC `EcCodeBitMap` bounds
checking against `HighestUserAddress`. GE already uses the same
`0xcd0` exception frame on ARM64EC and x64. Fifteen ntdll patches and the
GE-Proton11-9 ABI verifier come from unified `aurora-steam-native`
`4d4e948f9119`, with the vendored `EcCodeBitMap` bounds check from
`aurora-silicon/wine#4`; the manifest records the patch order, source commit,
commit override and replacement hashes.

The build checks that both ARM64X and ARM64EC views retain CHPE metadata
and GE's exports, adding only `__wine_qpc_arm64_info`. It rejects imports,
delay imports and new import thunks in `ntdll.dll`.

DXVK is built from `aurora-silicon/dxvk` (`530c4915029d`), which includes
Aurora's Borealis optimizations (storage OOM and event-query routing,
`VK_ERROR_DEVICE_LOST` unblocking, direct swapchain present and pre-acquire
offscreen flush, D3D11 `GetData` flush avoidance and `DiscardSlice`/`Map` null
storage guards, exact Sync2 shader access masks, per-image TBDR barriers,
unsynchronized depth passes, deferred WAR and pass-split avoidance, legacy push
descriptors and descriptor set cache, Borealis driver ID recognition, ROV
interlock lowering, and D3D9 tiler flush/query heuristics) and
GE's Wine-Wayland swapchain backpressure and HDR auto-detection patches,
followed by GE's seven remaining DXVK patches. The build cross-compiles both
ARM64X (`aarch64-windows`) and 32-bit x86 (`i386-windows`, with
`-mstackrealign` via `debian/dxvk-win32.txt`) DLL sets, checks PE machine type,
exports including ordinal-only entries, and imports against GE's matching Wine
directory before replacing `d3d8.dll`, `d3d9.dll`, `d3d10core.dll`,
`d3d11.dll` and `dxgi.dll` under both `files/lib/wine/dxvk/aarch64-windows` and
`files/lib/wine/dxvk/i386-windows`. GE's OpenVR bridge stays unchanged.

The build verifies every replacement against GE's original libraries before
packaging:
- `ntdll.so`, `winepulse.so` and `win32u.so`: refuses exported-symbol changes, additional
  NEEDED libraries or a GLIBC requirement above GE's original library, and
  retains its RPATH/RUNPATH (`win32u.so` also verifies all GE runtime dlopen
  SONAMEs).
- `libarm64ecfex.dll` and `libwow64fex.dll`: verifies PE export names and
  ordinals match GE's originals and every imported symbol resolves against GE's
  provider DLLs.
- `libarm64ecfex.so` and `libwow64fex.so`: verifies exported GLOBAL dynamic
  symbols match GE's originals, refuses new NEEDED libraries or symbol version
  requirements (including GLIBCXX), and retains original RPATH/RUNPATH.
- `d3d12.dll` and `d3d12core.dll`: verifies the PE machine (ARM64X) and export
  names match GE's `vkd3d-proton/aarch64-windows` originals and every imported
  symbol resolves against GE's Wine DLLs (API sets through `ucrtbase.dll` and
  `kernelbase.dll`).

All source hashes and exact GE, Wine, Wine-Staging, FEX, DXVK and vkd3d-proton commits
are recorded in `sources.json`, `debian/inputs.json`, and the installed
`manifest.json`.

`aurora-steam-native` recommends `aurora-proton`, so `apt install steam`
installs it by default while keeping it optional with `--no-install-recommends`.

The package is small: GE's full runtime is downloaded on first use, not included
in the `.deb`. Before starting Steam or Aurora Play, the launcher takes a shared
use lease, verifies the pinned archive SHA-256, extracts safely in a private
staging directory, verifies every packaged replacement digest against
`manifest.json`, replaces `ntdll.dll`, `ntdll.so`, `winepulse.so`, `win32u.so`, `libarm64ecfex.{dll,so}`,
`libwow64fex.{dll,so}`, the ARM64X and 32-bit x86 DXVK DLLs,
vkd3d-proton's `d3d12.dll` and `d3d12core.dll`, and the
compatibility-tool identifier, patches ARM64X import thunks, and atomically
publishes a writable revision. GE's other release files and bundled licences
remain. Preparation never writes into the system package tree.

The system manifest is under
`/usr/share/aurora-proton/Aurora-Proton11-9-<version>.ubuntu`, selected by
`/usr/share/aurora-proton/current`. The writable tool lives under
`${XDG_DATA_HOME:-$HOME/.local/share}/aurora-proton/<revision>`; the verified
archive is cached under `${XDG_CACHE_HOME:-$HOME/.cache}/aurora-proton`.
Allow about 620 MiB for the download plus roughly 2 GiB for the writable tool.
When no other Steam or Play session holds the use lease, `prepare-proton.py`
prunes managed copies of uninstalled revisions while migrating any personal
`user_settings.py` to the current revision.

Nonempty `STEAM_EXTRA_COMPAT_TOOLS_PATHS` takes precedence.
`AURORA_STEAM_PROTON=0` disables default download/preparation and path injection
without removing custom tools. For offline preparation, set
`AURORA_PROTON_ARCHIVE=/path/to/GE-Proton11-9-aarch64.tar.gz`; its checksum must
still match the installed manifest. No URL or checksum override is accepted.

## vkd3d-proton with Borealis patches

This package builds `aurora-silicon/vkd3d-proton` at `603cf870` (including all
merged Borealis PRs `#15..#38`) plus GE's swapchain-drain patch
(`0001-vkd3d-bound-present-waits-during-swapchain-drain.patch`).
Rasterizer ordered views through sample interlock require `mesa-vulkan-drivers`
with `aurora-silicon/mesa#2922` (`>= 27.0.0~devel.202612170351.26d1e3a6869`),
enforced in `Depends`. Borealis-specific behaviour is gated on the Borealis
driver and turned off by `VKD3D_CONFIG=skip_driver_workarounds`.

## ARM64X import thunks

During first-use preparation, `arm64x.py` adds Wine's eight-byte x86-64 hotpatch
prologue to 2,334 import thunks across 31 staged GE DLLs, verified against the
build-recorded counts and SHA-256 digests in the schema 2 manifest.
