import unittest
from email.parser import Parser
from pathlib import Path


class SteamGuestTests(unittest.TestCase):
    def test_launcher_upgrade_pulls_guest_for_native_x86_games(self):
        root = Path(__file__).resolve().parents[1]
        control = (root / "packages/aurora-steam-native/debian/control").read_text()
        packages = [Parser().parsestr(p) for p in control.split("\n\n")]
        launcher = next(p for p in packages if p["Package"] == "aurora-steam-native")
        self.assertIn("mesa-aurora-fex-guest", [dep.strip() for dep in launcher["Depends"].split(",")])
        self.assertNotIn("mesa-aurora-fex-guest", launcher.get("Recommends", ""))

    def test_launcher_depends_on_fex_rootfs(self):
        root = Path(__file__).resolve().parents[1]
        control = (root / "packages/aurora-steam-native/debian/control").read_text()
        packages = [Parser().parsestr(p) for p in control.split("\n\n")]
        launcher = next(p for p in packages if p["Package"] == "aurora-steam-native")
        depends = [dep.strip() for dep in launcher["Depends"].split(",")]
        self.assertIn("fex-emu-rootfs-ubuntu | fex-emu-rootfs", depends)

    def test_launcher_recommends_fex_emu_steam(self):
        root = Path(__file__).resolve().parents[1]
        control = (root / "packages/aurora-steam-native/debian/control").read_text()
        packages = [Parser().parsestr(p) for p in control.split("\n\n")]
        launcher = next(p for p in packages if p["Package"] == "aurora-steam-native")
        recommends = [dep.strip() for dep in launcher["Recommends"].split(",")]
        self.assertIn("fex-emu-steam", recommends)
