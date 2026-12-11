from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_default_command_runs_the_complete_pipeline(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "vericlaim", "CLM-SYN-001"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["decision"]["decision"], "covered")
        self.assertEqual(output["decision"]["route"], "automatic")


if __name__ == "__main__":
    unittest.main()
