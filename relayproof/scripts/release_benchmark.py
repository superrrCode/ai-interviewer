"""Deterministic mutation benchmark; no production performance claims."""
import json
from relayproof.release import VERSIONS, evaluate
from relayproof.core import ROOT

def main():
    seeds=range(20)
    counts={name:{"evaluations":0,"blocked":0,"allowed":0,"regressions":0,"invalid_baseline":0}
            for name in VERSIONS}
    for seed in seeds:
        for name in VERSIONS:
            report=evaluate(name,seed)
            result=counts[name]
            result["evaluations"]+=1
            result["blocked"]+=report["gate"]=="BLOCK"
            result["allowed"]+=report["gate"]=="ALLOW"
            result["regressions"]+=report["counts"]["REGRESSION"]
            result["invalid_baseline"]+=report["counts"]["INVALID_BASELINE"]
    n=len(seeds)
    assert counts["safe"]["allowed"]==n
    assert all(counts[v]["blocked"]==n for v in VERSIONS if v!="safe")
    assert all(row["invalid_baseline"]==0 for row in counts.values())
    report={"seed_range":[0,n-1],"seeds":n,"scenario_pairs":n*len(VERSIONS)*6,
            "isolated_version_runs":n*len(VERSIONS)*6*2,
            "single_defect_variants":6,"single_defect_variants_detected":6,
            "versions":counts,"scope":"Synthetic seeded fixtures with deliberately injected defects; not real traffic or general defect recall."}
    output=json.dumps(report,indent=2)
    (ROOT/"docs/release-benchmark.json").write_text(output+"\n")
    print(output)
if __name__=="__main__":main()
