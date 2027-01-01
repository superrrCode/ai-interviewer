"""Bridge to the independent Java ledger reconciler (JDK 21+ source mode)."""
from __future__ import annotations
import subprocess
from .core import ROOT
from .release import scenario_suite

def reconcile(report: dict) -> dict:
    suite = {s.name:s for s in scenario_suite(report["seed"])}
    records, names = [], []
    for item in report["scenarios"]:
        scenario=suite[item["id"]]
        for version in ("baseline","candidate"):
            name=f"{scenario.name}:{version}"
            names.append(name)
            result=item[version]
            records.append(f"BEGIN\t{name}\t{scenario.stock}\t{scenario.captured}")
            for effect in result["effects"]:
                records.append("\t".join(map(str,("EFFECT",effect["logical_key"],effect["operation"],
                    effect["order_id"],effect["amount"],effect["actor"]))))
            state=result["state"]
            records.append("\t".join(map(str,("END",state["stock"],state["refund"],state["refund_count"],state["ship_count"]))))
    proc=subprocess.run(["java",str(ROOT/"java/SettlementAudit.java")],
                        input="\n".join(records)+"\n",text=True,capture_output=True,timeout=30,check=True)
    results={}
    for line in proc.stdout.splitlines():
        key, reconciled, violations=line.split("\t")
        if key in results or key not in names or reconciled not in ("true","false"):
            raise RuntimeError("invalid result from Java ledger audit")
        results[key]={"reconciled":reconciled=="true","violations":int(violations)}
    if set(results)!=set(names):
        raise RuntimeError("Java audit omitted a scenario")
    return results
