"""KDE's System Monitor finds the GPU by the name of its platform driver."""
from pathlib import Path
import re
import unittest

PATCH = Path(__file__).resolve().parents[1] / 'packages/ksystemstats/patches/0001-apple-silicon-gpu-cpu-sensors.patch'


class KsystemstatsGpuDriverTests(unittest.TestCase):
    def test_every_apple_gpu_driver_is_accepted(self):
        accepted = set(re.findall(r'strcmp\(driver, "([^"]+)"\) != 0', PATCH.read_text()))
        # drm_aurora drives M3 and newer; asahi is the driver's older name.
        self.assertEqual(accepted, {'aurora', 'drm_aurora', 'asahi'})


if __name__ == '__main__':
    unittest.main()
