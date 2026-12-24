"""chromium rebuild recipe, Ubuntu snap pin, and packaging patch validation."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import recipe  # noqa: E402


class ChromiumRecipeTests(unittest.TestCase):
    def test_chromium_recipe_and_packaging_patch(self):
        loaded = recipe.load('chromium', root=ROOT)
        self.assertEqual(loaded['kind'], 'rebuild')
        self.assertEqual(loaded['version'], '156.0.8078.159-1+aurora1')
        self.assertEqual(loaded['debian']['archive'], 'debian')
        self.assertEqual(loaded['debian']['source'], 'chromium')
        self.assertEqual(loaded['debian']['version'], '156.0.8078.159-1')
        self.assertEqual(loaded['debian']['suite'], 'unstable')
        self.assertRegex(loaded['debian']['snapshot'], r'^[0-9]{8}T[0-9]{6}Z$')
        self.assertFalse(loaded.get('cross', True))

        packaging = (ROOT / 'packages/chromium/packaging.patch').read_text()
        self.assertIn('+ chromium-browser,', packaging)
        self.assertIn('+usr/bin/chromium usr/bin/chromium-browser', packaging)
        self.assertIn('- esbuild-wasm,', packaging)
        self.assertIn('- tsx,', packaging)
        self.assertIn('-system/node-ts.patch', packaging)

    def test_ubuntu_snap_pin_and_unattended_upgrades_block_snap_wrapper(self):
        pref = (ROOT / 'packages/aurora-archive-keyring/aurora.pref').read_text()
        self.assertIn('Package: chromium chromium-browser\nPin: release o=Ubuntu\nPin-Priority: -1', pref)
        uu = (ROOT / 'packages/aurora-archive-keyring/52aurora-unattended-upgrades').read_text()
        self.assertIn('"chromium";', uu)


if __name__ == '__main__':
    unittest.main()
