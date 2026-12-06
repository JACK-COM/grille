"""The entry point: a reader that closes early (`grille ... | head`) ends the run quietly."""
import subprocess
import sys
import unittest

from tests.harness import SRC


class Entry(unittest.TestCase):
    def test_a_closed_reader_exits_0_without_a_traceback(self):
        p = subprocess.Popen([sys.executable, str(SRC / "grille.py"), "help", "install"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert p.stdout is not None and p.stderr is not None
        p.stdout.close()
        self.assertEqual(p.wait(timeout=60), 0)
        self.assertNotIn("BrokenPipeError", p.stderr.read().decode())
        p.stderr.close()


if __name__ == "__main__":
    unittest.main()
