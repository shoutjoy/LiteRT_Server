import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class DownloadKits(unittest.TestCase):
    def test_complete_platform_kits_and_no_local_state(self):
        for target, label, launcher in (("windows", "Windows", "start.bat"), ("mac", "macOS", "start.command"), ("linux", "Linux", "start.sh")):
            with self.subTest(platform=target), zipfile.ZipFile(ROOT / "dist/downloads" / ("LiteRTLM-"+label+".zip")) as archive:
                names = archive.namelist()
                for required in (launcher, "apps/"+target+"/main.py", "tools/start_desktop.py", "requirements.txt", "AI_JENA/host.py"):
                    self.assertIn(required, names)
                self.assertTrue(any(name.startswith("docs/") for name in names))
                self.assertFalse(any(part in name.split("/") for name in names for part in ("__pycache__", ".git", ".venv", "settings.json", "engine.json", "studio.log")))
                content = archive.read(launcher)
                self.assertIn(b"tools", content)
                self.assertNotIn(b"../..", content)
                self.assertNotIn(b"..\\..", content)
                if target != "windows":
                    self.assertTrue(archive.getinfo("apps/"+target+"/"+launcher).external_attr >> 16 & 0o111)
    def test_mobile_installer_has_embedded_payload(self):
        data = (ROOT / "dist/downloads/Install-Mobile.sh").read_bytes()
        self.assertIn(b"#__LITERT_PAYLOAD__", data)
        self.assertIn(b"sha256", data.lower())
