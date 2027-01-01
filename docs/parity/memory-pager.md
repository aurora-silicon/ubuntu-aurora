# aurora-memory-pager

`aurora-memory-pager` `0.1.0-2` is a transitional safety update that disables
`aurora-pagerd` on Ubuntu 26.04 while loop-backed encrypted swapfile hangs
under memory pressure are resolved upstream.

- Existing `0.1.0-1` installations upgrading to `0.1.0-2` stop
  `aurora-pagerd.service` with a 20 s time limit (so an active `swapoff`
  cannot block `dpkg`), disable and purge it so it cannot start on the next
  boot, verify afterwards whether `aurora-pagerd` is still running (printing
  an immediate restart notice if so), remove
  `/usr/lib/systemd/zram-generator.conf.d/90-aurora-pagerd.conf`, and remove
  an unchanged `/etc/aurora/pager.conf` via `rm_conffile`.
- When no swap is active and `aurora-pagerd` has exited, `postinst` turns
  `zswap` off (`/sys/module/zswap/parameters/enabled` -> `N`) and reads it
  back; only if `zswap` reports `N`/`0` (or the parameter does not exist)
  does it start `dev-zram0.swap` immediately, otherwise it leaves `zram0`
  stopped and prints `"Please restart now."`. When old swap is still active,
  neither `zswap` nor `dev-zram0.swap` is changed until reboot.
- No swap files are deleted automatically. Users are instructed to delete old
  swap files in `/var/swap/aurora-pager` (or a custom `swap_dir` preserved in
  `/etc/aurora/pager.conf.dpkg-bak`) after restarting.
- New installations remain inert and leave Ubuntu's default `zram0` swap
  active.
