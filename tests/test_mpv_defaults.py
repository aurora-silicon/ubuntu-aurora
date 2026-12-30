"""Guardrails for aurora-system-fixes SDR-safe mpv defaults on Ubuntu."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / 'packages/aurora-system-fixes'


def parse_mpv_conf(text):
    """Split an mpv config file into (top_level_options, {profile: options}) dictionaries."""
    top = {}
    profiles = {}
    current = top
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('[') and line.endswith(']'):
            name = line[1:-1]
            current = profiles.setdefault(name, {})
            continue
        key, sep, value = line.partition('=')
        assert sep == '=', f'unexpected mpv config line: {raw!r}'
        current[key.strip()] = value.strip()
    return top, profiles


class MpvDefaultsTests(unittest.TestCase):
    def test_mpv_config_avoids_sdr_rgba16f_and_async_queues_while_preserving_hdr(self):
        conf = PKG / 'mpv-config'
        top, profiles = parse_mpv_conf(conf.read_text())

        # Top-level options: keep hwdec=auto-safe and disable redundant Vulkan
        # async queues (UPDATE_VO options that cannot toggle safely per-file).
        self.assertEqual(top.get('hwdec'), 'auto-safe')
        self.assertEqual(top.get('vulkan-async-compute'), 'no')
        self.assertEqual(top.get('vulkan-async-transfer'), 'no')
        # Do not disable target-colorspace-hint unconditionally at top level so
        # HDR playback keeps mpv's default passthrough and honors CLI flags.
        self.assertNotIn('target-colorspace-hint', top)

        self.assertIn('aurora-sdr', profiles)
        sdr = profiles['aurora-sdr']
        self.assertEqual(sdr.get('target-colorspace-hint'), 'no')
        self.assertEqual(sdr.get('profile-restore'), 'copy')
        cond = sdr.get('profile-cond', '')
        self.assertIn('get("video-params/gamma") ~= nil', cond)
        for trc in ('pq', 'hlg', 'scrgb', 'v-log', 's-log1', 's-log2'):
            self.assertIn(f'get("video-params/gamma") ~= "{trc}"', cond)
        self.assertIn('get("video-params/colormatrix") ~= "dolbyvision"', cond)
        self.assertIn('get("video-params/sig-peak", 1) <= 1', cond)
        # Never reference target-colorspace-hint in its own profile-cond.
        self.assertNotIn('target-colorspace-hint', cond)

    def test_rules_installs_etc_mpv_config_without_owning_mpv_conf(self):
        rules = (PKG / 'debian/rules').read_text()
        self.assertIn('install -Dm644 mpv-config $(PKG)/etc/mpv/config', rules)
        self.assertNotIn('/etc/mpv/mpv.conf', rules)
        for expected in (
            "grep -qx 'hwdec=auto-safe' mpv-config",
            "grep -qx 'vulkan-async-compute=no' mpv-config",
            "grep -qx 'vulkan-async-transfer=no' mpv-config",
            "grep -Fqx '[aurora-sdr]' mpv-config",
            "grep -qx 'profile-restore=copy' mpv-config",
            "grep -qx 'target-colorspace-hint=no' mpv-config",
        ):
            self.assertIn(expected, rules)
        self.assertIn(
            'rm_conffile /etc/mpv/mpv.conf 1.37~\n',
            (PKG / 'debian/aurora-system-fixes.maintscript').read_text(),
        )

    def test_mpv_parses_config_and_coexists_with_ubuntus_mpv_conf(self):
        mpv = shutil.which('mpv')
        if not mpv:
            self.skipTest('mpv not installed')
        # Direct include check.
        res = subprocess.run(
            [mpv, '--no-config', f'--include={PKG / "mpv-config"}', '--show-profile=aurora-sdr'],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res.stderr, '')
        self.assertIn('Profile aurora-sdr:', res.stdout)
        self.assertIn('target-colorspace-hint=no', res.stdout)

        # Coexistence check: mpv reads config before mpv.conf (Ubuntu's file),
        # so Ubuntu's hwdec=vaapi takes precedence while our Vulkan queue
        # settings and [aurora-sdr] profile stay active with zero warnings.
        with tempfile.TemporaryDirectory() as tmp:
            cfgdir = Path(tmp)
            shutil.copy2(PKG / 'mpv-config', cfgdir / 'config')
            (cfgdir / 'mpv.conf').write_text('hwdec=vaapi\n')
            res = subprocess.run(
                [mpv, f'--config-dir={cfgdir}', '--show-profile=aurora-sdr'],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(res.stderr, '')
            self.assertIn('Profile aurora-sdr:', res.stdout)
            self.assertIn('target-colorspace-hint=no', res.stdout)

            # Verbose load order check: config is parsed before mpv.conf.
            res_v = subprocess.run(
                [mpv, '-v', f'--config-dir={cfgdir}', '--idle=no'],
                capture_output=True, text=True, check=True,
            )
            out = res_v.stdout + res_v.stderr
            self.assertLess(
                out.index(f'Reading config file {cfgdir / "config"}'),
                out.index(f'Reading config file {cfgdir / "mpv.conf"}'),
            )
            self.assertIn("Setting option 'vulkan-async-compute' = 'no'", out)
            self.assertIn("Setting option 'vulkan-async-transfer' = 'no'", out)


if __name__ == '__main__':
    unittest.main()
