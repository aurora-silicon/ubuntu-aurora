"""Checks for the persistent linux-aurora ccache."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / '.github/workflows'
LINUX = "matrix.package.name == 'linux-aurora'"
ON_MAIN = ("github.ref == 'refs/heads/main'", "github.event_name != 'pull_request'")


class KernelBuildCacheTests(unittest.TestCase):
    def setUp(self):
        self.jobs = yaml.safe_load((WORKFLOWS / 'packages.yml').read_text())['jobs']
        self.steps = yaml.safe_load((WORKFLOWS / 'package-level.yml').read_text())['jobs']['build']['steps']

    def step(self, name):
        return next(s for s in self.steps if s.get('id') == name)

    def using(self, action, path):
        return [s for s in self.steps if s.get('uses', '').startswith(f'actions/{action}@')
                and s['with'].get('path') == path]

    def test_branches_restore_the_kernel_ccache_that_main_saves(self):
        path = '${{ runner.temp }}/aurora-kernel-ccache'
        [restore], [save] = self.using('cache/restore', path), self.using('cache/save', path)
        self.assertEqual(restore['id'], 'ccache')
        self.assertEqual(restore['if'], f"steps.reuse.outputs.hit != 'true' && {LINUX}")
        # A new configuration or rules file must not drop the whole cache.
        prefix = "deb-kernel-ccache-v1-${{ runner.arch }}-${{ hashFiles('images/base.json') }}-"
        self.assertEqual(restore['with']['key'], prefix + '${{ github.run_id }}')
        self.assertEqual(restore['with']['restore-keys'].strip(), prefix)
        self.assertEqual(self.step('build')['env']['AURORA_KERNEL_TOOLCHAIN'],
                         "${{ " + LINUX + " && hashFiles('images/base.json') || '' }}")

        for condition in (LINUX, "steps.build.outputs.ccache-outdated == 'true'", *ON_MAIN):
            self.assertIn(condition, save['if'])
        self.assertEqual(save['with']['key'], '${{ steps.ccache.outputs.cache-primary-key }}')

        # The job that copies it to GitHub's cache must use the same key and path,
        # or the builds of a branch do not find it.
        copy_job = self.jobs['kernel-ccache']
        self.assertEqual(copy_job['runs-on'], 'ubuntu-24.04-arm')
        self.assertIn("github.ref == 'refs/heads/main'", copy_job['if'])
        copy = next(s for s in copy_job['steps'] if s.get('uses', '').startswith('actions/cache/save@'))
        self.assertEqual(copy['with'], {key: restore['with'][key] for key in ('path', 'key')})

    def test_the_copy_job_covers_every_level_and_delays_no_other_job(self):
        copy_job = self.jobs['kernel-ccache']
        levels = sorted(name for name in self.jobs if name.startswith('level'))
        self.assertEqual(copy_job['needs'], ['plan', *levels])
        for level in levels:
            self.assertIn(f'needs.plan.outputs.{level}', copy_job['if'])
        for name, job in self.jobs.items():
            self.assertNotIn('kernel-ccache', job.get('needs', []), name)

    def test_a_failed_or_hung_copy_neither_fails_the_run_nor_blocks_the_next_one(self):
        copy_job = self.jobs['kernel-ccache']
        self.assertIs(copy_job['continue-on-error'], True)
        self.assertEqual(copy_job['timeout-minutes'], 15)
        # A step that runs out of time fails, before the job is cancelled.
        limits = [s['timeout-minutes'] for s in copy_job['steps'] if 'timeout-minutes' in s]
        self.assertEqual(len(limits), 2)
        self.assertLess(sum(limits), copy_job['timeout-minutes'])

    def test_the_packages_are_uploaded_before_the_ccache_copy(self):
        copy = self.steps.index(self.step('ccache-copy'))
        upload = self.steps[copy + 1]
        self.assertEqual(upload['with']['name'], 'kernel-ccache')
        for step in (self.steps[copy], upload):
            self.assertIs(step['continue-on-error'], True)
            self.assertLessEqual(step['timeout-minutes'], 5)
        provenance = next(s for s in self.steps if s.get('name', '').startswith('Record provenance'))
        for step in (self.step('attest'), self.step('upload'), provenance):
            self.assertLess(self.steps.index(step), copy)

    def test_a_cache_is_outdated_when_over_5_percent_of_the_compiles_were_new(self):
        # The container script is one single-quoted argument.
        run = self.step('build')['run'].replace("""'"'"'""", "'")
        program = run.split("--print-log-stats | awk '")[1].split("' &&")[0]
        for misses, direct, preprocessed, outdated in (
                (0, 1000, 0, False), (50, 940, 10, False), (51, 940, 9, True), (1000, 0, 0, True), (0, 0, 0, False)):
            stats = (f'cache_miss\t{misses}\ndirect_cache_hit\t{direct}\ndirect_cache_miss\t999\n'
                     f'preprocessed_cache_hit\t{preprocessed}\n')
            with self.subTest(misses=misses):
                result = subprocess.run(['awk', program], input=stats, text=True)
                self.assertEqual(result.returncode, 0 if outdated else 1)

    def test_github_gets_a_copy_when_it_has_none_or_the_objects_are_new(self):
        step = self.step('ccache-copy')
        for condition in (LINUX, "runner.environment == 'self-hosted'", "steps.build.outcome == 'success'", *ON_MAIN):
            self.assertIn(condition, step['if'])
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'aurora-kernel-ccache').mkdir()
            gh = root / 'gh'
            gh.write_text('#!/bin/sh\necho "$2" >> "$RUNNER_TEMP/queries"\n[ "$COPIES" != fail ] && echo "$COPIES"\n')
            gh.chmod(0o755)
            for outdated, copies, key, needed in (
                    ('', '1', 'prefix-', False), ('', '0', 'prefix-', True), ('true', '0', 'prefix-42', True),
                    ('true', '1', 'prefix-42', False), ('', 'fail', 'prefix-', True)):
                with self.subTest(outdated=outdated, copies=copies):
                    for name in ('queries', 'kernel-ccache.tar'):
                        (root / name).unlink(missing_ok=True)
                    (root / 'output').write_text('')
                    subprocess.run(['bash', '-eo', 'pipefail', '-c', step['run']], check=True, env={
                        **os.environ, 'PATH': f'{root}:{os.environ["PATH"]}', 'RUNNER_TEMP': temporary,
                        'GITHUB_OUTPUT': str(root / 'output'), 'GITHUB_REPOSITORY': 'o/r', 'GITHUB_RUN_ID': '42',
                        'KEY': 'prefix-42', 'OUTDATED': outdated, 'COPIES': copies})
                    self.assertEqual((root / 'queries').read_text(),
                                     f'repos/o/r/actions/caches?ref=refs/heads/main&key={key}\n')
                    self.assertEqual((root / 'output').read_text(), 'needed=true\n' if needed else '')
                    self.assertEqual((root / 'kernel-ccache.tar').exists(), needed)


if __name__ == '__main__':
    unittest.main()
