"""aurora-trackpad-click packages the Force Touch click helper and restore service."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import recipe


class TrackpadClickPackageTests(unittest.TestCase):
    def test_recipe_and_debian_files(self):
        loaded = recipe.load('aurora-trackpad-click', root=ROOT)
        self.assertEqual(loaded['kind'], 'upstream')
        self.assertEqual(loaded['source'], 'aurora-trackpad-click')
        self.assertTrue(loaded['upstream']['url'].startswith('https://codeload.github.com/aurora-silicon/aurora-platform/'))

        pkg = ROOT / 'packages/aurora-trackpad-click/debian'
        control = (pkg / 'control').read_text()
        rules = (pkg / 'rules').read_text()
        preset = (pkg / '90-aurora-trackpad.preset').read_text()

        self.assertIn('Package: aurora-trackpad-click', control)
        self.assertIn('Architecture: all', control)
        for dep in ('aurora-system-fixes', 'pkexec', 'polkitd', 'python3', 'systemd', 'udev'):
            with self.subTest(dep=dep):
                self.assertIn(dep, control)
        self.assertIn('$(MAKE) -C trackpad install DESTDIR=$(dest)', rules)
        self.assertIn('python3 -B -m unittest discover -s tests -p test_trackpad.py', rules)
        self.assertIn('dh_installsystemd --no-start', rules)
        self.assertIn('90-aurora-trackpad.preset', rules)
        self.assertEqual(preset.strip(), 'enable aurora-trackpad-restore.service')


if __name__ == '__main__':
    unittest.main()
