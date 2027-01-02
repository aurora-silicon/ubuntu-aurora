"""Verify desktop profile package selections in scripts/build-image."""
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILD_IMAGE = (ROOT / 'scripts/build-image').read_text()


def desktop_packages(desktop):
    match = re.search(
        r'(?ms)^  ' + re.escape(desktop) + r'\).*?packages\+=\((.*?)\);;$',
        BUILD_IMAGE,
    )
    assert match, desktop
    return match.group(1).split()


class ShellToolsTests(unittest.TestCase):
    def test_command_lookup_hook_is_installed_before_apt_update(self):
        # Record the actual --include list passed to mmdebstrap for each
        # profile. Installing the helper with the desktop is too late.
        start = BUILD_IMAGE.index('sources=()')
        stop = BUILD_IMAGE.index('mkdir -p "$mountroot"/{dev,proc,sys,run,boot}', start)
        self.assertLess(stop, BUILD_IMAGE.index('apt-get -o Acquire::Languages=none update'))
        setup = """
            desktop=$1
            pockets=resolute mirror=mirror components=main keyring=key suite=resolute mountroot=root
            mmdebstrap() { printf '%s\\n' "$@"; }
        """
        for desktop in ('gnome', 'minimal'):
            with self.subTest(desktop=desktop):
                args = subprocess.check_output(['bash', '-euc', setup + BUILD_IMAGE[start:stop],
                                                'bootstrap', desktop], text=True)
                include, = [arg for arg in args.splitlines() if arg.startswith('--include=')]
                self.assertEqual('command-not-found' in include.split('=', 1)[1].split(','), desktop == 'gnome')


    def test_gnome_ships_shell_tools(self):
        gnome = desktop_packages('gnome')
        base = re.search(r'(?ms)^packages=\((.*?)\)\n', BUILD_IMAGE).group(1).split()
        for package in ('nano', 'bash-completion', 'rsync'):
            self.assertIn(package, gnome)
            self.assertNotIn(package, base)


class DesktopPackageTests(unittest.TestCase):
    def test_gnome_decodes_video_in_hardware(self):
        # Without it GStreamer has no VP9 parser, and VP9 stays on the CPU.
        self.assertIn('gstreamer1.0-plugins-bad', desktop_packages('gnome'))

    def test_gnome_ships_eight_desktop_language_packs(self):
        gnome = desktop_packages('gnome')
        kde = desktop_packages('kde')
        base = re.search(r'(?ms)^packages=\((.*?)\)\n', BUILD_IMAGE).group(1).split()
        for lang in ('en', 'es', 'fr', 'de', 'it', 'pt', 'ru', 'zh-hans'):
            for package in (f'language-pack-{lang}', f'language-pack-gnome-{lang}'):
                self.assertIn(package, gnome)
                self.assertNotIn(package, kde)
                self.assertNotIn(package, base)

    def test_gnome_ships_extensions_app(self):
        gnome = desktop_packages('gnome')
        kde = desktop_packages('kde')
        base = re.search(r'(?ms)^packages=\((.*?)\)\n', BUILD_IMAGE).group(1).split()
        self.assertIn('gnome-extensions-app', gnome)
        self.assertNotIn('gnome-extensions-app', kde)
        self.assertNotIn('gnome-extensions-app', base)

    def test_desktop_profiles_ship_aurora_trackpad_click(self):
        gnome = desktop_packages('gnome')
        kde = desktop_packages('kde')
        base = re.search(r'(?ms)^packages=\((.*?)\)\n', BUILD_IMAGE).group(1).split()
        self.assertIn('aurora-trackpad-click', gnome)
        self.assertIn('aurora-trackpad-click', kde)
        self.assertNotIn('aurora-trackpad-click', base)


if __name__ == '__main__':
    unittest.main()
