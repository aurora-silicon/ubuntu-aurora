"""Checks for the patched GameMode rebuild recipe."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH_NAME = '0001-do-not-limit-games-to-cores-with-l3.patch'
GAMEMODE_BINARIES = (
    'gamemode',
    'gamemode-daemon',
    'gamemode-dev',
    'libgamemode0',
    'libgamemodeauto0',
)


class GameModePackageTests(unittest.TestCase):
    def test_recipe_carries_signed_l3_core_detection_patch(self):
        directory = ROOT / 'packages' / 'gamemode'
        recipe = json.loads((directory / 'recipe.json').read_text())
        self.assertEqual(recipe['source'], 'gamemode')
        self.assertEqual(recipe['kind'], 'rebuild')
        self.assertTrue(recipe['version'].startswith(recipe['debian']['version'] + '+aurora'))
        patch = directory / 'patches' / PATCH_NAME
        text = patch.read_text()
        self.assertIn('daemon/gamemode-cpu.c', text)
        self.assertIn('all_have_l3', text)
        self.assertIn('Signed-off-by: ', text)

    def test_unattended_upgrades_protects_all_gamemode_binaries(self):
        config = (ROOT / 'packages/aurora-archive-keyring/52aurora-unattended-upgrades').read_text()
        patterns = re.findall(r'^\s*"([^"]+)";', config, re.M)
        for name in GAMEMODE_BINARIES:
            with self.subTest(package=name):
                self.assertTrue(any(re.match(pattern, name) for pattern in patterns),
                                f'{name} is not covered by 52aurora-unattended-upgrades')


if __name__ == '__main__':
    unittest.main()
