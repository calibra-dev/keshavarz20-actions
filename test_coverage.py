import unittest
from coverage_ledger import load_plan, summarize

class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.modules=load_plan()
        self.case=self.modules[0]["cases"][0]["id"]
    def test_empty_evidence_is_not_run(self):
        result=summarize(self.modules,[])
        self.assertEqual(result["executed_cases"],0)
        self.assertEqual(result["totals"]["NOT_RUN"],result["planned_cases"])
        self.assertEqual(result["verdict"],"INCOMPLETE")
        self.assertEqual(len(self.modules),60)
    def test_reject_pass_without_evidence(self):
        with self.assertRaises(ValueError):summarize(self.modules,[{"id":self.case,"status":"PASS"}])
    def test_reject_unjustified_skip(self):
        with self.assertRaises(ValueError):summarize(self.modules,[{"id":self.case,"status":"NOT_APPLICABLE"}])
    def test_failure_and_partial_coverage(self):
        row={"id":self.case,"status":"FAIL","observed":"Synthetic failure","method":"fixture","evidence_ref":"fixture-test","target":"in-memory","observed_at":"2026-01-01T00:00:00Z"}
        result=summarize(self.modules,[row])
        self.assertEqual(result["verdict"],"KNOWN_FAILURES")
        self.assertEqual(result["executed_cases"],1)
        self.assertGreater(result["totals"]["NOT_RUN"],0)
    def test_unknown_and_duplicate(self):
        with self.assertRaises(ValueError):summarize(self.modules,[{"id":"unknown","status":"NOT_RUN"}])
        with self.assertRaises(ValueError):summarize(self.modules,[{"id":self.case,"status":"NOT_RUN"}]*2)

if __name__=="__main__":unittest.main()
