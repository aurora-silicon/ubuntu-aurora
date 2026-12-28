from pathlib import Path
import subprocess
import unittest

CONFIG = Path(__file__).resolve().parents[1] / 'packages/aurora-boot/grub/40-aurora-console.cfg'


def menu(**settings):
    """GRUB_TIMEOUT_STYLE and GRUB_TIMEOUT as grub-mkconfig sees them after /etc/default/grub's SETTINGS."""
    lines = ''.join(f"{name}='{value}'\n" for name, value in settings.items())
    script = f'{lines}. "$1"\necho "${{GRUB_TIMEOUT_STYLE-}} ${{GRUB_TIMEOUT-}}"'
    return subprocess.run(['sh', '-c', script, 'sh', str(CONFIG)], check=True, capture_output=True, text=True).stdout.split()


class StartMenuWaitTests(unittest.TestCase):
    def test_ubuntus_hidden_menu_waits_for_a_key(self):
        # With 0, GRUB starts before it reads a key, so Esc does not open the menu.
        self.assertEqual(menu(GRUB_TIMEOUT_STYLE='hidden', GRUB_TIMEOUT='0'), ['hidden', '1'])

    def test_a_five_second_menu_is_hidden(self):
        self.assertEqual(menu(GRUB_TIMEOUT='5'), ['hidden', '1'])

    def test_the_owners_values_win(self):
        self.assertEqual(menu(GRUB_TIMEOUT_STYLE='menu', GRUB_TIMEOUT='10'), ['menu', '10'])
        self.assertEqual(menu(GRUB_TIMEOUT_STYLE='hidden', GRUB_TIMEOUT='3'), ['hidden', '3'])
        self.assertEqual(menu(GRUB_TIMEOUT_STYLE='menu', GRUB_TIMEOUT='0'), ['menu', '0'])


if __name__ == '__main__':
    unittest.main()
