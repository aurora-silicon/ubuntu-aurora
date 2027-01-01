# aurora-memory-pager

`aurora-memory-pager` `0.1.0-2` is a transitional safety update that disables
`aurora-pagerd` on Ubuntu 26.04 while loop-backed encrypted swapfile hangs
under memory pressure are resolved upstream.

- Existing `0.1.0-1` installations upgrading to `0.1.0-2` stop and disable
  `aurora-pagerd.service`, remove `/usr/lib/systemd/zram-generator.conf.d/90-aurora-pagerd.conf`,
  start `dev-zram0.swap` immediately when no swap is active, remove unchanged
  `/etc/aurora/pager.conf`, and safely remove inactive
  `/var/swap/aurora-pager/swapfile<number>` files immediately and via a
  one-shot boot unit (`aurora-memory-pager-cleanup.service`).
- Custom `swap_dir` locations are never deleted automatically; their path is
  noted if present in `/etc/aurora/pager.conf.dpkg-bak`.
- New installations remain inert and leave Ubuntu's default `zram0` swap
  active.
