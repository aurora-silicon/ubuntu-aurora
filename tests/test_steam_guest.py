import unittest
from email.parser import Parser
from pathlib import Path


class SteamGuestTests(unittest.TestCase):
    def test_launcher_depends_on_runtime_vulkan_proton_fex_and_gui_stack(self):
        root = Path(__file__).resolve().parents[1]
        control = (root / "packages/aurora-steam-native/debian/control").read_text()
        packages = [Parser().parsestr(p) for p in control.split("\n\n")]
        launcher = next(p for p in packages if p["Package"] == "aurora-steam-native")
        depends = [dep.strip() for dep in launcher["Depends"].split(",")]
        recommends = [dep.strip() for dep in launcher.get("Recommends", "").split(",") if dep.strip()]
        for required in (
            "aurora-proton",
            "fex-emu",
            "fex-emu-steam",
            "gir1.2-adw-1",
            "gir1.2-gtk-4.0",
            "mesa-aurora-fex-guest",
            "mesa-vulkan-drivers",
            "python3-gi",
        ):
            with self.subTest(dep=required):
                self.assertIn(required, depends)
                self.assertNotIn(required, recommends)
