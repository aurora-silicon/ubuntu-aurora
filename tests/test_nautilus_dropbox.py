"""Tests for the nautilus-dropbox recipe and aarch64 patch."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / 'packages' / 'nautilus-dropbox'


class NautilusDropboxTests(unittest.TestCase):
    def test_recipe_and_source_pin_match(self):
        recipe = json.loads((PKG / 'recipe.json').read_text())
        sources = json.loads((ROOT / 'sources.json').read_text())
        pin = sources['nautilus-dropbox']

        self.assertEqual(recipe['source'], 'nautilus-dropbox')
        self.assertEqual(recipe['kind'], 'upstream')
        self.assertEqual(recipe['upstream']['pin'], 'nautilus-dropbox')
        self.assertTrue(recipe['version'].startswith(pin['version'] + '-'))
        self.assertIn(pin['commit'], pin['source_url'])
        self.assertEqual(pin['archive_root'], f"nautilus-dropbox-{pin['commit']}")
        self.assertEqual(len(pin['sha256']), 64)

    def test_control_splits_cli_and_nautilus_extension(self):
        control = (PKG / 'debian' / 'control').read_text()
        stanzas = [s.strip() for s in control.strip().split('\n\n')]
        by_pkg = {}
        for stanza in stanzas[1:]:
            for line in stanza.splitlines():
                if line.startswith('Package: '):
                    by_pkg[line.split(': ', 1)[1].strip()] = stanza

        self.assertEqual(set(by_pkg), {'dropbox-cli', 'nautilus-dropbox'})
        self.assertIn('Architecture: all', by_pkg['dropbox-cli'])
        # Hard dependency on python3-gpg ensures downloaded Dropbox binaries
        # are always PGP-verified rather than falling back to unverified install.
        self.assertIn('python3-gpg', by_pkg['dropbox-cli'])
        self.assertIn('Architecture: arm64', by_pkg['nautilus-dropbox'])
        self.assertIn('dropbox-cli (= ${source:Version})', by_pkg['nautilus-dropbox'])

    def test_aarch64_patch_listed_and_allows_aarch64(self):
        series = (PKG / 'debian' / 'patches' / 'series').read_text().splitlines()
        self.assertIn('0001-support-linux-aarch64.patch', series)
        patch = (PKG / 'debian' / 'patches' / '0001-support-linux-aarch64.patch').read_text()
        self.assertIn("+        if arch in ('x86_64', 'aarch64'):", patch)
        self.assertIn('test_plat_aarch64', patch)


if __name__ == '__main__':
    unittest.main()
