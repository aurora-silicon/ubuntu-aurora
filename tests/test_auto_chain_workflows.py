from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / '.github/workflows'
SCRIPT = ROOT / 'scripts/resolve-chained-run.py'
_spec = spec_from_loader('resolve_chained_run', SourceFileLoader('resolve_chained_run', str(SCRIPT)))
resolver = module_from_spec(_spec)
_spec.loader.exec_module(resolver)


class UbuntuAutoChainTests(unittest.TestCase):
    def test_resolve_nightly_builds_variants_without_a_payload_since_the_newest_snapshot(self):
        releases = [
            {'tag_name': 'testing-20261220.12', 'published_at': '2026-12-20T01:55:18Z'},
            {'tag_name': 'testing-20261219.10', 'published_at': '2026-12-19T01:33:19Z'},
            {'tag_name': 'testing-20261221.13', 'published_at': '2026-12-21T01:00:00Z', 'draft': True},
            {'tag_name': 'payload-ubuntu-gnome-50487859224', 'published_at': '2026-12-20T02:26:51Z'},
            {'tag_name': 'payload-ubuntu-minimal-50487857116', 'published_at': '2026-12-20T01:40:00Z'},
        ]
        result = resolver.resolve_nightly(releases)
        self.assertTrue(result['should_build'])
        self.assertEqual(result['release_tag'], 'testing-20261220.12')
        self.assertEqual(result['profiles'], ['ubuntu-minimal'])

    def test_resolve_nightly_skips_when_every_variant_is_current_or_no_snapshot(self):
        releases = [{'tag_name': 'testing-20261220.12', 'published_at': '2026-12-20T01:55:18Z'}] + [
            {'tag_name': f'payload-{p}-1', 'published_at': '2026-12-20T03:00:00Z'} for p in resolver.PROFILES]
        self.assertFalse(resolver.resolve_nightly(releases)['should_build'])
        self.assertFalse(resolver.resolve_nightly([])['should_build'])

    def test_nightly_schedule_builds_and_publishes_without_the_opt_in_var(self):
        images = yaml.load((WORKFLOWS / 'images.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(len(images['on']['schedule']), 1)
        self.assertIn("github.event_name == 'schedule' && github.ref == 'refs/heads/main'",
                      images['jobs']['resolve']['if'])
        self.assertIn('resolve-chained-run.py nightly', (WORKFLOWS / 'images.yml').read_text())
        payload = yaml.load((WORKFLOWS / 'publish-payload.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertIn("github.event.workflow_run.event == 'schedule'", payload['jobs']['resolve']['if'])

    def test_resolve_images_skips_when_publish_or_deploy_did_not_succeed(self):
        sha = '88788823baf58a3827db55a290e6e6c94d460204'
        for jobs in (
            [],
            [{'name': 'publish', 'conclusion': 'skipped'}],
            [{'name': 'publish', 'conclusion': 'success'}, {'name': 'deploy', 'conclusion': 'skipped'}],
        ):
            result = resolver.resolve_images(jobs, [], sha, '10')
            self.assertFalse(result['should_build'])
            self.assertEqual(result['profiles'], [])
            self.assertEqual(result['release_tag'], '')

    def test_resolve_images_picks_testing_release_matching_run_number_and_sha(self):
        sha = '88788823baf58a3827db55a290e6e6c94d460204'
        jobs = [
            {'name': 'publish', 'conclusion': 'success'},
            {'name': 'deploy / deploy', 'conclusion': 'success'},
        ]
        releases = [
            {'tag_name': 'edge-20261219.10', 'draft': False, 'target_commitish': sha,
             'published_at': '2026-12-19T06:53:22Z'},
            {'tag_name': 'testing-20261219.9', 'draft': False, 'target_commitish': sha,
             'published_at': '2026-12-19T05:45:11Z'},
            {'tag_name': 'testing-20261219.10', 'draft': False, 'target_commitish': sha,
             'published_at': '2026-12-19T06:53:21Z'},
        ]
        result = resolver.resolve_images(jobs, releases, sha, '10')
        self.assertTrue(result['should_build'])
        self.assertEqual(result['release_tag'], 'testing-20261219.10')
        self.assertEqual(result['profiles'], ['ubuntu-gnome', 'ubuntu-minimal'])

    def test_resolve_images_fails_loudly_when_testing_release_missing(self):
        jobs = [
            {'name': 'publish', 'conclusion': 'success'},
            {'name': 'deploy / deploy', 'conclusion': 'success'},
        ]
        with self.assertRaisesRegex(ValueError, 'no matching testing-\\*\\.10 release'):
            resolver.resolve_images(jobs, [], 'a' * 40, '10')

    def test_resolve_payloads_publishes_built_non_expired_profiles_in_order(self):
        jobs = [{'name': 'image (ubuntu-gnome)', 'steps': [
            {'name': resolver.EDGE_STEP_NAME, 'conclusion': 'skipped'},
        ]}]
        artifacts = [
            {'name': 'ubuntu-minimal-candidate', 'expired': False},
            {'name': 'ubuntu-gnome-candidate', 'expired': False},
        ]
        result = resolver.resolve_payloads(jobs, artifacts)
        self.assertTrue(result['should_publish'])
        self.assertEqual(result['profiles'], ['ubuntu-gnome', 'ubuntu-minimal'])

    def test_resolve_payloads_skips_edge_images_and_empty_runs(self):
        edge_jobs = [{'name': 'image (ubuntu-gnome)', 'steps': [
            {'name': resolver.EDGE_STEP_NAME, 'conclusion': 'success'},
        ]}]
        artifacts = [{'name': 'ubuntu-gnome-candidate', 'expired': False}]
        edge_result = resolver.resolve_payloads(edge_jobs, artifacts)
        self.assertFalse(edge_result['should_publish'])
        self.assertEqual(edge_result['profiles'], [])

        empty_result = resolver.resolve_payloads([], [])
        self.assertFalse(empty_result['should_publish'])
        self.assertEqual(empty_result['profiles'], [])

    def test_workflows_guard_auto_chaining_with_opt_in_var_and_preserve_dispatch(self):
        images = yaml.load((WORKFLOWS / 'images.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(images['on']['workflow_run']['workflows'], ['Ubuntu Aurora packages'])
        self.assertEqual(images['on']['workflow_run']['branches'], ['main'])
        self.assertIn('profile', images['on']['workflow_dispatch']['inputs'])
        self.assertIn('release-tag', images['on']['workflow_dispatch']['inputs'])
        self.assertIn("vars.AUTO_BUILD_IMAGES == 'true'", images['jobs']['resolve']['if'])
        self.assertIn("github.event.workflow_run.head_branch == 'main'", images['jobs']['resolve']['if'])

        payload = yaml.load((WORKFLOWS / 'publish-payload.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(payload['on']['workflow_run']['workflows'], ['Ubuntu Aurora images'])
        self.assertEqual(payload['on']['workflow_run']['branches'], ['main'])
        self.assertIn('profile', payload['on']['workflow_dispatch']['inputs'])
        self.assertIn('image-run', payload['on']['workflow_dispatch']['inputs'])
        self.assertIn("vars.AUTO_BUILD_IMAGES == 'true'", payload['jobs']['resolve']['if'])
        self.assertIn("github.event.workflow_run.head_branch == 'main'", payload['jobs']['resolve']['if'])


if __name__ == '__main__':
    unittest.main()
