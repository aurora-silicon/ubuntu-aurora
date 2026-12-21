"""Checks for the package of the shared kernel."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class KernelPackageTests(unittest.TestCase):
    def test_the_kernel_package_has_no_debconf_script(self):
        rules = (ROOT / 'packages/linux-aurora/debian/rules').read_text()
        self.assertIn('\noverride_dh_installdebconf:\n\n', rules)


if __name__ == '__main__':
    unittest.main()
