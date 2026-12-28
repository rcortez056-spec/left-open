import unittest
from pathlib import Path


class DemoTests(unittest.TestCase):
    def test_demo_runs_the_same_code_as_the_tool(self):
        self.assertEqual(Path("docs/core.py").read_text(), Path("left_open/core.py").read_text())


if __name__ == "__main__":
    unittest.main()
