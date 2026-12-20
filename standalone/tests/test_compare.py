import unittest
from compare_tasks import run

class BenchmarkTests(unittest.TestCase):
    def test_measurement_labels_failures_and_exact_matches(self):
        class Fixture:
            def stream(self,messages,cancel):
                yield "391"
        rows=run(Fixture(),2)
        self.assertEqual(rows[0]["correct"],2)
        self.assertEqual(rows[1]["correct"],0)
        self.assertTrue(all(r["p95_ms"]>=0 and r["runs"]==2 for r in rows))
    def test_errors_are_reported(self):
        class Fixture:
            def stream(self,*a): raise OSError("offline")
        self.assertTrue(all(r["errors"] for r in run(Fixture(),1)))
