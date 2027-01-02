"""Verify powerdevil 4:6.6.7-0ubuntu0.1 rebuild recipe carries the external DRM connector backlight fix."""
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
RECIPE_DIR = ROOT / 'packages/powerdevil'
PATCH_NAME = '0001-external-drm-connector-backlight.patch'
PATCH_SHA256 = 'e5870759063bc705522e73b0667f11d25296c0ac680296185eb8bfa5ae202f96'
POWERDEVIL_BINARIES = (
    'libpowerdevilcore2',
    'powerdevil',
    'powerdevil-data',
    'powerdevil-dev',
)


class PowerdevilRecipeTests(unittest.TestCase):
    def test_recipe_carries_external_drm_connector_backlight_patch(self):
        recipe = json.loads((RECIPE_DIR / 'recipe.json').read_text())
        self.assertEqual(recipe['source'], 'powerdevil')
        self.assertEqual(recipe['kind'], 'rebuild')
        self.assertEqual(recipe['debian'], {'source': 'powerdevil', 'version': '4:6.6.7-0ubuntu0.1'})
        suffix = recipe['version'].removeprefix('4:6.6.7-0ubuntu0.1+aurora')
        self.assertNotEqual(suffix, recipe['version'])
        self.assertGreaterEqual(int(suffix), 1)
        self.assertEqual(recipe.get('alarm'), ['powerdevil'])

        patch_dir = RECIPE_DIR / 'patches'
        self.assertEqual(sorted(p.name for p in patch_dir.glob('*.patch')), [PATCH_NAME])

        patch_path = patch_dir / PATCH_NAME
        self.assertEqual(hashlib.sha256(patch_path.read_bytes()).hexdigest(), PATCH_SHA256)
        patch_text = patch_path.read_text()
        self.assertIn('+++ b/daemon/controllers/backlightsysfs_linux.cpp', patch_text)
        self.assertIn('+++ b/daemon/controllers/backlightsysfs_linux.h', patch_text)
        self.assertIn('+++ b/autotests/backlightexternaltest.cpp', patch_text)
        self.assertIn('O_WRONLY | O_TRUNC | O_NOFOLLOW | O_CLOEXEC', patch_text)
        self.assertIn('isExternalConnectorBacklight', patch_text)
        self.assertIn('if (BUILD_TESTING AND CMAKE_SYSTEM_NAME STREQUAL Linux)', patch_text)

    def test_unattended_upgrades_blacklists_powerdevil_binaries(self):
        config = (ROOT / 'packages/aurora-archive-keyring/52aurora-unattended-upgrades').read_text()
        patterns = re.findall(r'^\s*"([^"]+)";', config, re.M)
        for name in POWERDEVIL_BINARIES:
            with self.subTest(package=name):
                self.assertTrue(
                    any(re.match(pattern, name) for pattern in patterns),
                    f'{name} is not covered by 52aurora-unattended-upgrades',
                )


if __name__ == '__main__':
    unittest.main()
