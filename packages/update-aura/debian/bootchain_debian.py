#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Debian layout for Aurora's shared Stage 2 updater.

bootchain.py is alarm-aurora's copy of fedora-aurora's shared updater,
unchanged. It owns the DT ABI generation guard, the aura-try trial, the
boot-time commit and the guard. Debian's kernel packages already use its
default paths, so this file only changes what differs from Fedora:

- linux-image-<release> installs /boot/vmlinuz-<release> and
  /usr/lib/modules/<release>/{dtb/apple/,dtb-abi};
- GRUB boots with the device tree U-Boot hands it, so there is no /boot/dtb
  link or /boot/dtb-<release> copy to keep (as on Arch);
- apt removes packages, so the refusal names `apt remove`;
- GRUB boots the newest Aurora kernel (*-aurora<N> or *-aurora) first even when a kernel
  of another flavour, such as an Asahi kernel kept for recovery after an
  upgrade from Asahi Debian or Ubuntu, has a higher version
  (/etc/default/grub.d/49-aurora-kernel-first.cfg sets GRUB_TOP_LEVEL), so
  the menu that picks the device trees puts it first too.
"""
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

_spec = importlib.util.spec_from_file_location(
    'bootchain', Path(os.environ.get('BOOTCHAIN_MODULE', Path(__file__).with_name('bootchain.py'))))
bootchain = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bootchain)
Refused = bootchain.Refused

# The shared refusal names Fedora's command and its /boot/dtb link.
_DNF = re.compile(r"`sudo dnf remove ((?:'[^']*'(?: |(?=`)))+)`")


def _newest_aurora(names):
    """The kernel the drop-in promotes: the last one in its `sort -V`.

    `~` sorts before everything, so 7.5.0-rc1-aurora1 is older than 7.5.0-aurora1.
    """
    keys = {name.replace('-rc', '~rc', 1): name for name in names}
    return keys[subprocess.run(['sort', '-V'], input='\n'.join(keys), check=True, text=True,
                               stdout=subprocess.PIPE, env={**os.environ, 'LC_ALL': 'C'}
                               ).stdout.splitlines()[-1]]


class DebianUpdate(bootchain.Update):
    def __init__(self, root=Path('/'), env=None, allow_downgrade=False):
        super().__init__(root, env, allow_downgrade)
        if self.env.get('AURORA_STAGE2_ALLOW_DOWNGRADE') == '1':
            self.allow_downgrade = True

    def boot_menu(self, images):
        menu = super().boot_menu(images)
        # Like the drop-in, skip a kernel whose initrd is not there (yet).
        aurora = {entry[1]: entry for entry in menu if re.search(r'-aurora[0-9]*$', entry[1])
                  and self.path(f'/boot/initrd.img-{entry[1]}').exists()}
        if aurora:
            # The drop-in's own order: grub_vercmp puts 7.3.0-10-aurora after 7.3.0-aurora1.
            newest = aurora[_newest_aurora(aurora)]
            menu.remove(newest)
            menu.insert(0, newest)
        return menu

    def plan(self):
        try:
            return super().plan()
        except Refused as error:
            message = str(error)
            if 'sudo dnf remove ' not in message:
                raise
            match = _DNF.search(message)
            if not match:
                raise
            # No package owns a rescue copy, so apt cannot name or remove it.
            paths = re.findall(r"'[^']*'", match[1])
            rescue = [p for p in paths if p.startswith("'/boot/vmlinuz-0-rescue-")]
            owned = [p for p in paths if p not in rescue]
            commands = []
            if owned:
                commands.append(f'`sudo apt remove $(dpkg-query -S {" ".join(owned)} | cut -d: -f1)`')
            if rescue:
                commands.append(f'`sudo rm {" ".join(rescue)}`, `sudo update-grub`')
            message = (message[:match.start()] + ' and '.join(commands) +
                       message[match.end():]).replace('Stage 2 and /boot/dtb are kept', 'Stage 2 is kept')
            raise Refused(message) from None

    def apply(self):
        selected, _source, _own, payload = self.plan()
        payload = self.sign(payload)
        target = self.target()
        if target.is_symlink():
            raise Refused('Stage 2 target is a symlink')
        previous = target.read_bytes() if target.exists() else None
        if previous is not None and self.supports_trial():
            if previous != payload:
                self.stage_trial(selected, payload)
            else:
                unloaded = self.stage1_hold(target)
                self.withdraw_stale_trial(selected, reason=unloaded)
                if unloaded:
                    self.keep(selected, target, unloaded)
        elif previous != payload and (hold := self.stage2_hold(target, payload)):
            self.keep(selected, target, hold)
        elif previous != payload:
            # Finish and sync the candidate before changing even the backup.
            fd, name = tempfile.mkstemp(prefix=f'.{target.name}.', dir=target.parent)
            staged = Path(name)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fchmod(stream.fileno(), 0o644)
                    os.fsync(stream.fileno())
                if staged.read_bytes() != payload:
                    raise Refused('Stage 2 read-back failed')
                if previous is not None:
                    bootchain.replace_file(target.with_name(target.name + '.old'), previous)
                with bootchain.keep_open(target):
                    os.replace(staged, target)
                    bootchain.sync_renamed(target)
            finally:
                staged.unlink(missing_ok=True)
        elif (unloaded := self.stage1_hold(target)):
            self.keep(selected, target, unloaded)
        print(f'Stage 2 {"left unchanged" if self.held else "verified"} at {target}; DTBs from kernel {selected}')


def main():
    parser = bootchain.argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--commit', action='store_true')
    parser.add_argument('--guard', action='store_true')
    parser.add_argument('--retry', action='store_true')
    parser.add_argument('--wait-probe', action='store_true')
    parser.add_argument('--allow-downgrade', action='store_true')
    args = parser.parse_args()
    try:
        update = DebianUpdate(allow_downgrade=args.allow_downgrade)
        if args.guard:
            update.guard()
        elif args.wait_probe:
            update.wait_probe()
        elif args.commit:
            update.commit()
        elif args.retry:
            update.retry_trial()
        elif args.check:
            update.plan()
        else:
            update.apply()
    except (Refused, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'update-aura: {error}; keeping the last complete Stage 2 and trial evidence', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
