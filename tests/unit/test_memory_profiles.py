import importlib.util
from pathlib import Path
import unittest


MODULE = Path(__file__).parents[2] / "ansible" / "filter_plugins" / "ai_node_filters.py"
spec = importlib.util.spec_from_file_location("ai_node_filters", MODULE)
filters = importlib.util.module_from_spec(spec)
spec.loader.exec_module(filters)


class MemoryProfileTests(unittest.TestCase):
    def test_balanced_reference_targets(self):
        for visible, expected in ((62.5, 48), (94.0, 72), (125.65, 96), (189.0, 144)):
            with self.subTest(visible=visible):
                self.assertEqual(
                    expected, filters.memory_plan(visible, "balanced")["targetGiB"]
                )

    def test_large_and_maximum_keep_cpu_reserve(self):
        self.assertEqual(115, filters.memory_plan(125.65, "large")["targetGiB"])
        self.assertEqual(115, filters.memory_plan(125.65, "maximum")["targetGiB"])

    def test_system_does_not_set_a_target(self):
        self.assertIsNone(filters.memory_plan(125.65, "system")["targetGiB"])

    def test_custom_target_cannot_exceed_visible_memory(self):
        self.assertEqual(100, filters.memory_plan(125.65, "100")["targetGiB"])
        with self.assertRaisesRegex(ValueError, "exceeds"):
            filters.memory_plan(125.65, "126")


if __name__ == "__main__":
    unittest.main()
