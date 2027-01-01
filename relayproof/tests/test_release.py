import json
import subprocess
import sys
import unittest
from relayproof.release import VERSIONS, evaluate
from relayproof.reconcile import reconcile

class ReleaseTests(unittest.TestCase):
    def test_safe_release(self):
        for seed in (0,42,999):
            r=evaluate("safe",seed)
            self.assertEqual(r["gate"],"ALLOW")
            self.assertEqual(r["counts"]["PASS"],6)
    def test_each_mutation_has_exact_expected_regression(self):
        mapping={"retry-double-refund":"retry-after-commit","duplicate-shipment":"duplicate-webhook",
                 "ship-before-capture":"out-of-order","authorization-bypass":"permission",
                 "oversell":"stock-contention","refund-over-cap":"refund-cap"}
        for version, expected in mapping.items():
            for seed in (0,42,193):
                with self.subTest(version=version,seed=seed):
                    r=evaluate(version,seed)
                    self.assertEqual(r["gate"],"BLOCK")
                    self.assertEqual([s["id"] for s in r["scenarios"] if s["status"]=="REGRESSION"],[expected])
                    self.assertEqual(r["counts"]["INVALID_BASELINE"],0)
    def test_all_defects(self):
        r=evaluate("all-regressions",42)
        self.assertEqual(r["counts"]["REGRESSION"],6)
        self.assertEqual(r["scenarios"][0]["candidate"]["trace"]["duplicate_effects"],1)
        self.assertEqual(r["scenarios"][1]["candidate"]["trace"]["duplicate_effects"],1)
    def test_retry_committed_even_when_response_lost(self):
        row=evaluate("retry-double-refund",42,"retry-after-commit")["scenarios"][0]
        self.assertEqual(row["baseline"]["deliveries"][0]["transport"],"response-lost")
        self.assertEqual(row["baseline"]["deliveries"][1]["outcome"],"deduplicated")
        self.assertEqual(row["candidate"]["deliveries"][1]["outcome"],"committed")
        self.assertEqual(row["candidate"]["state"]["refund"],2*row["baseline"]["state"]["refund"])
    def test_determinism_and_isolation(self):
        self.assertEqual(evaluate("safe",7),evaluate("safe",7))
        evaluate("all-regressions",7)
        self.assertEqual(evaluate("safe",7)["gate"],"ALLOW")
    def test_unknown_version(self):
        with self.assertRaises(ValueError): evaluate("unknown")
    def test_cli_exit_gate(self):
        for version, code in (("safe",0),("retry-double-refund",1)):
            result=subprocess.run([sys.executable,"-m","relayproof.release","--candidate",version],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,code,result.stderr)
            self.assertEqual(json.loads(result.stdout)["gate"],"ALLOW" if code==0 else "BLOCK")
    def test_java_ledger_if_available(self):
        import shutil
        if not shutil.which("java"): self.skipTest("JDK 21 not available")
        r=reconcile(evaluate("all-regressions",42))
        self.assertEqual(len(r),12)
        self.assertTrue(all(v["reconciled"] for v in r.values()))
        self.assertTrue(all(v["violations"]==0 for k,v in r.items() if k.endswith(":baseline")))
        self.assertTrue(all(v["violations"]>0 for k,v in r.items() if k.endswith(":candidate")))

if __name__=="__main__": unittest.main()
