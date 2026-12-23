"""The image's units: what the build turns off, and what an upgrade turns back on.

Runs scripts/image-presets and aurora-boot's real postinst on a small root with
systemctl --root. Starts and policy-rc.d need a running systemd and are not covered here.
"""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOOT = ROOT / 'packages/aurora-boot'
BODY = {'service': '[Service]\nExecStart=/bin/true\n', 'socket': '[Socket]\nListenStream=/run/x\n',
        'path': '[Path]\nPathExists=/x\n', 'timer': '[Timer]\nOnCalendar=daily\n'}
LATE = {'grub2-common.service': 'multi-user', 'grub-initrd-fallback.service': 'multi-user',
        'keyboard-setup.service': 'sysinit', 'console-setup.service': 'multi-user',
        'setvtrgb.service': 'sysinit', 'ssl-cert.service': 'multi-user', 'openvpn.service': 'multi-user',
        'update-notifier-download.timer': 'timers', 'update-notifier-motd.timer': 'timers'}
EARLY = {'cups-browsed.service': 'multi-user', 'systemd-oomd.socket': 'sockets', 'systemd-oomd.service': 'multi-user',
         'anacron.service': 'multi-user', 'anacron.timer': 'timers', 'man-db.timer': 'timers',
         'fwupd-refresh.timer': 'timers'}
ON = {'cups.socket': 'sockets', 'avahi-daemon.service': 'multi-user'}


@unittest.skipUnless(shutil.which('systemctl') and shutil.which('dpkg'), 'needs systemctl and dpkg')
class ImageUnitsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name)
        self.units = self.root / 'usr/lib/systemd/system'
        self.units.mkdir(parents=True)
        for unit, target in {**LATE, **EARLY, **ON, 'ufw.service': 'multi-user', 'rsyslog.service': 'multi-user'}.items():
            self.unit(self.units / unit, target)
        shutil.copytree(BOOT / 'preset', self.root / 'usr/lib/systemd/system-preset',
                        ignore=shutil.ignore_patterns('user'))
        self.marker = self.root / 'etc/systemd/system/ssh.service.d/10-aurora-host-keys.conf'
        self.marker.parent.mkdir(parents=True)
        self.marker.write_text('[Service]\n')

    @staticmethod
    def unit(path, target):
        path.write_text(f'[Unit]\nDescription=x\n{BODY[path.suffix[1:]]}[Install]\nWantedBy={target}.target\n')

    def systemctl(self, *args):
        return subprocess.run(['systemctl', f'--root={self.root}', *args], capture_output=True, text=True)

    def enabled(self, unit):
        return self.systemctl('is-enabled', unit).stdout.strip() == 'enabled'

    # The image build

    def image_presets(self, action):
        subprocess.run([str(ROOT / 'scripts/image-presets'), action, str(self.root)], check=True,
                       env={**os.environ, 'AURORA_PRESET_TEST': '1'})

    def build(self):
        # As dracut ships its units: static to systemctl, but a preset links them.
        elsewhere = self.root / 'usr/lib/dracut'
        elsewhere.mkdir(parents=True)
        (elsewhere / 'dracut-x.service').write_text('[Service]\nExecStart=/bin/true\n')
        (self.units / 'dracut-x.service').symlink_to('../../dracut/dracut-x.service')
        self.image_presets('start')
        self.systemctl('preset-all', '--preset-mode=full')
        self.image_presets('finish')

    def test_image_keeps_ubuntus_units_on(self):
        self.build()
        for unit in (*LATE, *EARLY, *ON):
            with self.subTest(unit=unit):
                self.assertTrue(self.enabled(unit))
        self.assertFalse(self.enabled('rsyslog.service'))

    def test_first_boot_changes_nothing(self):
        self.build()
        result = self.systemctl('preset-all', '--preset-mode=enable-only')
        self.assertNotRegex(result.stdout + result.stderr, r'(?m)^(Created symlink|Removed) ')

    def test_service_installed_later_is_on(self):
        self.build()
        self.unit(self.units / 'nginx.service', 'multi-user')
        # deb-systemd-helper does this on a first installation.
        self.systemctl('preset', '--preset-mode=enable-only', 'nginx.service')
        self.assertTrue(self.enabled('nginx.service'))

    # The upgrade

    def upgrade(self, version='20261018.12'):
        before = {unit for unit in (*LATE, *EARLY) if self.enabled(unit)}
        subprocess.run(['sh', str(BOOT / 'debian/aurora-boot.postinst'), 'configure', version], check=True,
                       env={**os.environ, 'DPKG_ROOT': str(self.root)}, capture_output=True, text=True)
        return {unit for unit in (*LATE, *EARLY) if self.enabled(unit)} - before

    def printing_on(self):
        self.systemctl('enable', *ON)

    def test_old_image_gets_everything(self):
        self.printing_on()
        self.assertEqual(self.upgrade(), {*LATE, *EARLY})

    def test_beta_3_image_gets_only_the_new_units(self):
        self.printing_on()
        self.assertEqual(self.upgrade('20261018.13'), set(LATE))

    def test_owner_without_printing_gets_no_cups_browsed(self):
        self.assertNotIn('cups-browsed.service', self.upgrade())

    def test_masked_and_partly_enabled_services_are_left_alone(self):
        self.systemctl('mask', 'systemd-oomd.service', 'keyboard-setup.service')
        self.systemctl('enable', 'anacron.timer')
        enabled = self.upgrade()
        for unit in ('systemd-oomd.socket', 'console-setup.service', 'anacron.service'):
            with self.subTest(unit=unit):
                self.assertNotIn(unit, enabled)
        self.assertIn('grub2-common.service', enabled)

    def test_administrators_preset_wins(self):
        preset = self.root / 'etc/systemd/system-preset/10-local.preset'
        preset.parent.mkdir(parents=True)
        preset.write_text('disable man-db.timer\n')
        self.assertNotIn('man-db.timer', self.upgrade())

    def test_firewall_that_was_switched_on_loads_at_boot(self):
        conf = self.root / 'etc/ufw/ufw.conf'
        conf.parent.mkdir(parents=True)
        for text, expected in (('ENABLED=no\n', False), ('ENABLED=yes\n', True)):
            with self.subTest(text=text):
                conf.write_text(text)
                self.upgrade()
                self.assertEqual(self.enabled('ufw.service'), expected)

    def test_other_systems_new_installs_and_later_upgrades_are_left_alone(self):
        self.assertEqual(self.upgrade('20261018.14'), set())
        self.assertEqual(self.upgrade(''), set())
        self.marker.unlink()
        self.assertEqual(self.upgrade(), set())


if __name__ == '__main__':
    unittest.main()
