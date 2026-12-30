"""Steam ships Valve's MIT Steam Input udev rules and loads uinput on install."""
from email.parser import Parser
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STEAM = ROOT / 'packages/aurora-steam-native/debian'


class SteamControllerTests(unittest.TestCase):
    def test_steam_ships_controller_rules_without_conflicting_with_steam_devices(self):
        base = json.loads((ROOT / 'images/base.json').read_text())
        self.assertNotIn('multiverse', base['components'])

        control = (STEAM / 'control').read_text()
        packages = [Parser().parsestr(p) for p in control.strip().split('\n\n')]
        steam = next(p for p in packages if p['Package'] == 'steam')
        depends = [dep.strip() for dep in steam['Depends'].split(',')]
        self.assertIn('kmod', depends)
        self.assertIn('udev', depends)
        self.assertNotIn('steam-devices', depends)
        for relation in ('Provides', 'Conflicts', 'Replaces', 'Breaks'):
            with self.subTest(relation=relation):
                values = [item.strip() for item in steam.get(relation, '').split(',') if item.strip()]
                self.assertNotIn('steam-devices', values)

    def test_steam_installs_valve_mit_steam_input_udev_rules(self):
        rules_file = STEAM / '60-steam-input.rules'
        text = rules_file.read_text()
        for snippet in (
            'KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"',
            'ATTRS{idVendor}=="28de"',
            'ATTRS{idVendor}=="054c", ATTRS{idProduct}=="0ce6"',
            'ATTRS{idVendor}=="054c", ATTRS{idProduct}=="05c4"',
            'ATTRS{idVendor}=="057e", ATTRS{idProduct}=="2009"',
        ):
            with self.subTest(snippet=snippet):
                self.assertIn(snippet, text)

        debian_rules = (STEAM / 'rules').read_text()
        self.assertIn(
            'install -D -m644 debian/60-steam-input.rules debian/steam/usr/lib/udev/rules.d/60-aurora-steam-input.rules',
            debian_rules,
        )
        self.assertNotIn('/usr/lib/udev/rules.d/60-steam-input.rules', debian_rules)

        copyright_text = (STEAM / 'copyright').read_text()
        self.assertIn('Files: debian/60-steam-input.rules', copyright_text)
        self.assertIn('Valve Software', copyright_text)

    def test_install_reloads_rules_and_loads_uinput_on_live_host(self):
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory)
            for name, status in (('modprobe', 1), ('udevadm', 1), ('systemd-detect-virt', '$CHROOT')):
                (tools / name).write_text(f'#!/bin/sh\necho "{name} $*"\nexit {status}\n')
                (tools / name).chmod(0o755)
            postinst = tools / 'postinst'
            postinst.write_text((STEAM / 'steam.postinst').read_text().replace('/run/udev/control', str(tools / 'control')))

            def run(action, chroot=1):
                return subprocess.run(
                    ['sh', str(postinst), action],
                    check=True,
                    text=True,
                    stdout=subprocess.PIPE,
                    env={'PATH': f'{tools}:/usr/bin:/bin', 'CHROOT': str(chroot)},
                ).stdout.splitlines()

            # Without a running udevd, and in an image build, the host is left alone.
            self.assertEqual(run('configure'), [])
            with socket.socket(socket.AF_UNIX) as control:
                control.bind(str(tools / 'control'))
                self.assertEqual(run('configure', chroot=0), ['systemd-detect-virt -q --chroot'])
                self.assertEqual(run('abort-upgrade'), [])
                self.assertEqual(
                    run('configure'),
                    [
                        'systemd-detect-virt -q --chroot',
                        'udevadm control --reload-rules',
                        'modprobe -q uinput',
                        'udevadm trigger --sysname-match=uinput',
                    ],
                )


if __name__ == '__main__':
    unittest.main()
