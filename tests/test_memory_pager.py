"""Check that the transitional aurora-memory-pager 0.1.0-2 safety update disables loop swap, restores zram0, and cleans up unused swapfiles safely."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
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

    def test_never_installs_daemon_loop_or_zram_override_and_carries_notice(self):
        rules = (PACKAGE / 'debian/rules').read_text()
        self.assertNotIn('install-memory-pager', rules)
        self.assertNotIn('zram-size = 0', rules)
        self.assertNotIn('modprobe@loop.service', rules)
        self.assertIn('aurora-memory-pager-cleanup', rules)
        postinst = (PACKAGE / 'debian/aurora-memory-pager.postinst').read_text()
        self.assertIn('deb-systemd-invoke stop aurora-pagerd.service', postinst)
        self.assertIn('deb-systemd-helper disable aurora-pagerd.service', postinst)
        self.assertIn('systemctl start dev-zram0.swap', postinst)
        notice = (
            'The memory pager has been switched off because it could freeze the '
            'computer when memory runs out. Please save your work and restart soon. '
            'Normal memory compression (zram) is back after that.'
        )
        self.assertIn(notice, postinst)
        for doc in ('debian/NEWS', 'debian/README.Debian'):
            collapsed = ' '.join((PACKAGE / doc).read_text().split())
            self.assertIn(notice, collapsed)

    def test_cleanup_script_only_removes_inactive_regular_swapfiles(self):
        cleanup = PACKAGE / 'debian/aurora-memory-pager-cleanup'
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            swap_dir = tmp / 'aurora-pager'
            swap_dir.mkdir()
            sf0 = swap_dir / 'swapfile0'
            sf1 = swap_dir / 'swapfile1'
            sf2 = swap_dir / 'swapfile2'
            sf3 = swap_dir / 'swapfile3'
            other = swap_dir / 'keep-me'
            sf0.write_bytes(b'inactive')
            sf1.write_bytes(b'active-swap')
            sf2.write_bytes(b'active-loop')
            sf3.symlink_to(other)
            other.write_bytes(b'user-file')

            proc_swaps = tmp / 'swaps'
            proc_swaps.write_text(f'Filename\tType\tSize\tUsed\tPriority\n{sf1}\tfile\t1024\t0\t50\n')
            sys_block = tmp / 'sys_block'
            loop0 = sys_block / 'loop0/loop'
            loop0.mkdir(parents=True)
            (loop0 / 'backing_file').write_text(f'{sf2}\n')

            env = dict(os.environ,
                       AURORA_PAGER_SWAP_DIR=str(swap_dir),
                       AURORA_PAGER_PROC_SWAPS=str(proc_swaps),
                       AURORA_PAGER_SYS_BLOCK=str(sys_block))
            proc = subprocess.run(['sh', str(cleanup)], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(sf0.exists())
            self.assertTrue(sf1.exists())
            self.assertTrue(sf2.exists())
            self.assertTrue(sf3.is_symlink())
            self.assertTrue(other.exists())
            self.assertTrue(swap_dir.is_dir())

            # Once active refs and non-swapfiles are gone, swap_dir itself is removed.
            sf1.unlink()
            sf2.unlink()
            sf3.unlink()
            other.unlink()
            (swap_dir / 'swapfile7').write_bytes(b'inactive2')
            proc2 = subprocess.run(['sh', str(cleanup)], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertFalse(swap_dir.exists())
