"""Exercise the actual Python extractor embedded in the portable installer."""
import base64
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MARKER = b"\n#__LITERT_PAYLOAD__\n"


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.carrier = (ROOT / "mobile/Install-Mobile.sh").read_bytes()
        self.header, encoded = self.carrier.split(MARKER, 1)
        self.payload = base64.b64decode(encoded.replace(b"\n", b""), validate=True)
        self.extractor = self.header.decode().split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]

    def extract(self, carrier, target):
        return subprocess.run([sys.executable, "-", str(carrier), str(target)],
                              input=self.extractor, text=True, encoding="utf-8", capture_output=True,
                              env=dict(os.environ, PYTHONIOENCODING="utf-8"))

    def test_portable_payload_is_complete_and_extractor_works(self):
        digest = hashlib.sha256(self.payload).hexdigest().encode()
        self.assertIn(digest, self.header)
        with zipfile.ZipFile(io.BytesIO(self.payload)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("mobile/install.sh", archive.namelist())
            self.assertIn("mobile/server.py", archive.namelist())
            self.assertNotIn("mobile/Install-Mobile.sh", archive.namelist())
            with tempfile.TemporaryDirectory(prefix="mobile-installer-check-") as temporary:
                target = Path(temporary) / "app"
                result = self.extract(ROOT / "mobile/Install-Mobile.sh", target)
                self.assertEqual(result.returncode, 0, result.stderr)
                for name in archive.namelist():
                    self.assertEqual((target / name).read_bytes(), archive.read(name))

    def test_corruption_rejected_before_extracting(self):
        with tempfile.TemporaryDirectory(prefix="mobile-installer-check-") as temporary:
            carrier = Path(temporary) / "damaged.sh"
            modified = bytearray(self.payload)
            modified[10] ^= 1
            carrier.write_bytes(self.header + MARKER + base64.encodebytes(modified))
            target = Path(temporary) / "app"
            result = self.extract(carrier, target)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(target.exists())

    def test_traversal_rejected_even_with_valid_checksum(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("mobile/../../outside.txt", "unsafe")
        payload = buffer.getvalue()
        header = re.sub(rb'hexdigest\(\) != "[0-9a-f]{64}"',
                        b'hexdigest() != "' + hashlib.sha256(payload).hexdigest().encode() + b'"', self.header)
        extractor = header.decode().split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
        with tempfile.TemporaryDirectory(prefix="mobile-installer-check-") as temporary:
            carrier = Path(temporary) / "invalid.sh"
            carrier.write_bytes(header + MARKER + base64.encodebytes(payload))
            target = Path(temporary) / "app"
            result = subprocess.run([sys.executable, "-", str(carrier), str(target)],
                                    input=extractor, text=True, encoding="utf-8", capture_output=True,
                                    env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
