"""Check that the transitional aurora-memory-pager 0.1.0-2 safety update disables loop swap cleanly for next boot without live zswap/zram0/daemon-reload changes or swapfile deletion."""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'packages/aurora-memory-pager'


class MemoryPagerTests(unittest.TestCase):
    def test_transitional_safety_recipe(self):
        recipe = json.loads((PACKAGE / 'recipe.json').read_text())
        self.assertEqual(recipe['source'], 'aurora-memory-pager')
        self.assertEqual(recipe['version'], '0.1.0-2')
        self.assertEqual(recipe['kind'], 'upstream')
        self.assertEqual(recipe['upstream']['pin'], 'aurora-memory-pager')
        control = (PACKAGE / 'debian/control').read_text()
        self.assertIn('Architecture: arm64', control)
        self.assertNotIn('aurora-memory-pager', (ROOT / 'packages/aurora-boot/debian/control').read_text())
        maint = (PACKAGE / 'debian/aurora-memory-pager.maintscript').read_text()
        self.assertIn('rm_conffile /etc/aurora/pager.conf 0.1.0-2~ aurora-memory-pager', maint)

    def test_no_swapfile_cleanup_shipped_and_no_daemon_or_loop(self):
        self.assertFalse((PACKAGE / 'debian/aurora-memory-pager-cleanup').exists())
        self.assertFalse((PACKAGE / 'debian/aurora-memory-pager-cleanup.service').exists())
        rules = (PACKAGE / 'debian/rules').read_text()
        self.assertNotIn('install-memory-pager', rules)
        self.assertNotIn('zram-size = 0', rules)
        self.assertNotIn('modprobe@loop.service', rules)
        self.assertNotIn('aurora-memory-pager-cleanup', rules)
        parity = (ROOT / 'docs/parity/memory-pager.md').read_text()
        self.assertNotIn('aurora-memory-pager-cleanup', parity)
        self.assertIn('No swap files are deleted automatically', parity)

    def test_postinst_bounded_stop_no_live_zswap_zram_or_reload_and_honest_notices(self):
        postinst_path = PACKAGE / 'debian/aurora-memory-pager.postinst'
        proc = subprocess.run(['sh', '-n', str(postinst_path)], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        postinst = postinst_path.read_text()
        self.assertIn('dpkg --compare-versions "$2" lt-nl 0.1.0-2~', postinst)
        self.assertIn('timeout -k 2 18 deb-systemd-invoke stop aurora-pagerd.service', postinst)
        self.assertEqual(postinst.count('deb-systemd-invoke stop'), 1)
        self.assertIn('[ -r /proc/swaps ] && command -v awk >/dev/null 2>&1 || return 0', postinst)
        self.assertIn('deb-systemd-helper disable aurora-pagerd.service', postinst)
        self.assertNotIn('zswap', postinst)
        self.assertNotIn('dev-zram0.swap', postinst)
        self.assertNotIn('daemon-reload', postinst)
        self.assertIn('pager_is_running', postinst)
        self.assertIn('non_zram_swap_active', postinst)
        self.assertIn('ActiveState', postinst)
        self.assertIn('MainPID', postinst)
        self.assertIn('/proc/[0-9]*/comm', postinst)
        self.assertIn('Please restart now.', postinst)
        self.assertNotIn('aurora-memory-pager-cleanup', postinst)
        self.assertNotIn('swapfile', postinst)

        active_warn = (
            'The old swap is still in use. Close large programs, save your work '
            'and restart NOW: until the restart the computer can still freeze.'
        )
        idle_notice = (
            'The memory pager is now off. Please restart to get normal '
            'compressed memory back.'
        )
        cleanup_note = (
            'After the restart you can delete the old swap files in '
            '/var/swap/aurora-pager to get the disk space back.'
        )
        self.assertIn(active_warn, postinst)
        self.assertIn(idle_notice, postinst)
        self.assertIn(cleanup_note, postinst)
        readme = ' '.join((PACKAGE / 'debian/README.Debian').read_text().split())
        self.assertIn(active_warn, readme)
        self.assertIn(idle_notice, readme)
        self.assertIn(cleanup_note, readme)
        news = ' '.join((PACKAGE / 'debian/NEWS').read_text().split())
        self.assertIn('restart NOW: until the restart the computer can still freeze.', news)
        self.assertIn(cleanup_note, news)
