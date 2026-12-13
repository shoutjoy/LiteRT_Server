from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/windows"))
from litert_manager.metrics import engine_usage


class MetricsTests(unittest.TestCase):
    def test_processes_sum_per_engine_without_double_counting_engines(self):
        prefix = "pid_{}_luid_0x00000001_0x00000002_phys_0_eng_{}_engtype_3D"
        result = engine_usage([(prefix.format(1, 0), 35), (prefix.format(2, 0), 25),
                               (prefix.format(1, 1), 50)])
        self.assertEqual(result, {0x100000002: 60})

    def test_invalid_instances_and_overflow(self):
        self.assertEqual(engine_usage([("invalid", 40)]), {})
        self.assertEqual(engine_usage([("pid_1_luid_0x0_0x2_phys_0_eng_0", 150)]), {2: 100})
