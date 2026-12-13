from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/windows"))
from litert_manager.instance import SingleInstance


class InstanceTests(unittest.TestCase):
    def test_second_process_notifies_and_cannot_acquire(self):
        with tempfile.TemporaryDirectory() as folder:
            first = SingleInstance(folder)
            self.assertTrue(first.acquire())
            try:
                code = ("import sys; sys.path.insert(0, sys.argv[1]); "
                        "from litert_manager.instance import SingleInstance; "
                        "guard=SingleInstance(sys.argv[2]); "
                        "acquired=guard.acquire(); guard.close(); "
                        "raise SystemExit(1 if acquired else 0)")
                result = subprocess.run([sys.executable, "-c", code,
                                         str(ROOT / "apps/windows"), folder], timeout=10)
                self.assertEqual(result.returncode, 0)
                self.assertTrue(first.poll())
            finally:
                first.close()
            replacement = SingleInstance(folder)
            try:
                self.assertTrue(replacement.acquire())
                self.assertFalse(replacement.poll())
            finally:
                replacement.close()

    def test_process_exit_releases_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            code = ("import os, sys; sys.path.insert(0, sys.argv[1]); "
                    "from litert_manager.instance import SingleInstance; "
                    "guard=SingleInstance(sys.argv[2]); "
                    "assert guard.acquire(); os._exit(0)")
            subprocess.run([sys.executable, "-c", code,
                            str(ROOT / "apps/windows"), folder], check=True, timeout=10)
            guard = SingleInstance(folder)
            try:
                self.assertTrue(guard.acquire())
            finally:
                guard.close()
