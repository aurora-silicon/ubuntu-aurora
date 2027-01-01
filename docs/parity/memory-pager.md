# aurora-memory-pager

`aurora-memory-pager` `0.1.0-2` is a transitional safety update that disables
`aurora-pagerd` on Ubuntu 26.04 while loop-backed encrypted swapfile hangs
under memory pressure are resolved upstream.

- Existing `0.1.0-1` installations upgrading to `0.1.0-2` stop
  `aurora-pagerd.service` with a 20 s time limit (so an active `swapoff`
  cannot block `dpkg`), disable and purge it via `deb-systemd-helper` so it
  cannot start on the next boot, verify afterwards whether `aurora-pagerd` is
  still running (printing an immediate restart notice if so), remove
  `/usr/lib/systemd/zram-generator.conf.d/90-aurora-pagerd.conf`, and remove
  an unchanged `/etc/aurora/pager.conf` via `rm_conffile`.
- `postinst` does not write to `zswap`, does not start `dev-zram0.swap`, and
  does not call `systemctl --system daemon-reload`, avoiding live zswap/zram0
  activation while old swap may still be active; normal `zram0` returns on
  the next boot.
- When any non-`zram` swap is active in `/proc/swaps`, `postinst` prints an
  urgent warning to close large programs, save work, and restart immediately
  because the freeze risk lasts until reboot; otherwise it reports that the
  pager is off and prompts for a restart to restore compressed memory.
- No swap files are deleted automatically. Users are instructed to delete old
  swap files in `/var/swap/aurora-pager` (or a custom `swap_dir` preserved in
  `/etc/aurora/pager.conf.dpkg-bak`) after restarting.
- New installations remain inert and leave Ubuntu's default `zram0` swap
  active.
