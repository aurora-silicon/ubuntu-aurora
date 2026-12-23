"""Checks for the cache of pinned source archives."""
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github/workflows/package-level.yml'


class SourceArchiveCacheTests(unittest.TestCase):
    def test_only_main_saves_the_upstream_inputs(self):
        steps = [s for s in yaml.safe_load(WORKFLOW.read_text())['jobs']['build']['steps']
                 if s.get('with', {}).get('path') == 'cache/sources']
        self.assertEqual([s['uses'].split('@')[0] for s in steps], ['actions/cache/restore', 'actions/cache/save'])
        restore, save = steps
        self.assertEqual(restore['id'], 'sources')
        self.assertEqual(save['with']['key'], '${{ steps.sources.outputs.cache-primary-key }}')
        for condition in ("github.ref == 'refs/heads/main'", "github.event_name != 'pull_request'",
                          "steps.sources.outputs.cache-hit != 'true'", "steps.source.outputs.key != ''"):
            self.assertIn(condition, save['if'])


if __name__ == '__main__':
    unittest.main()
