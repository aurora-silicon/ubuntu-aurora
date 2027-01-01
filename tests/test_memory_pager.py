"""Check that the transitional aurora-memory-pager 0.1.0-2 safety update disables loop swap, bounds daemon stop, restores zram0 cleanly without zswap, and deletes no swap files."""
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

    def test_postinst_bounded_stop_process_check_zram_zswap_and_notices(self):
        postinst_path = PACKAGE / 'debian/aurora-memory-pager.postinst'
        proc = subprocess.run(['sh', '-n', str(postinst_path)], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        postinst = postinst_path.read_text()
        self.assertIn('dpkg --compare-versions "$2" lt-nl 0.1.0-2~', postinst)
        self.assertIn('timeout -k 2 18 deb-systemd-invoke stop aurora-pagerd.service', postinst)
        self.assertIn('deb-systemd-helper disable aurora-pagerd.service', postinst)
        zswap_idx = postinst.index("printf 'N\\n' > /sys/module/zswap/parameters/enabled")
        zswap_read_idx = postinst.index('zswap_enabled=$(cat /sys/module/zswap/parameters/enabled')
        zram_idx = postinst.index('systemctl start dev-zram0.swap')
        self.assertLess(zswap_idx, zswap_read_idx)
        self.assertLess(zswap_read_idx, zram_idx)
        self.assertIn('zram0 was left stopped to avoid double compression. Please restart now.', postinst)
        self.assertIn('pager_is_running', postinst)
        self.assertIn('ActiveState', postinst)
        self.assertIn('MainPID', postinst)
        self.assertIn('/proc/[0-9]*/comm', postinst)
        self.assertIn('Please restart now.', postinst)
        self.assertNotIn('aurora-memory-pager-cleanup', postinst)
        self.assertNotIn('swapfile', postinst)

        notice = (
            'The memory pager has been switched off because it could freeze the '
            'computer when memory runs out. Please save your work and restart soon. '
            'Normal memory compression (zram) is back after that.'
        )
        cleanup_note = (
            'After the restart you can delete the old swap files in '
            '/var/swap/aurora-pager to get the disk space back.'
        )
        self.assertIn(notice, postinst)
        self.assertIn(cleanup_note, postinst)
        for doc in ('debian/NEWS', 'debian/README.Debian'):
            collapsed = ' '.join((PACKAGE / doc).read_text().split())
            self.assertIn(notice, collapsed)
            self.assertIn(cleanup_note, collapsed)
