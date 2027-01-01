"""Stateful differential release testing, with isolated SQLite sandboxes.

Only synthetic payment and inventory records are affected. The release oracle is
independent of the candidate implementation and checks committed facts, not HTTP
success codes.
"""
from __future__ import annotations

import ctypes
import json
import random
import sqlite3
import subprocess
import tempfile
from dataclasses import dataclass, asdict
from pathlib import Path
from .core import ROOT

VERSIONS = {
    "safe": "Correct reference behavior",
    "retry-double-refund": "Retry ignores refund idempotency",
    "duplicate-shipment": "Duplicate dispatch decrements stock twice",
    "ship-before-capture": "Dispatch allowed before payment capture",
    "authorization-bypass": "Unauthorized refund accepted",
    "oversell": "Stock availability check removed",
    "refund-over-cap": "Refund exceeds captured payment",
    "all-regressions": "All six defects enabled",
}

@dataclass(frozen=True)
class Event:
    key: str
    operation: str
    order: str
    amount: int = 0
    actor: str = "operator"

@dataclass(frozen=True)
class Scenario:
    name: str
    title: str
    detail: str
    stock: int
    captured: int
    events: tuple[Event, ...]
    expected: dict[str, int]

def scenario_suite(seed: int) -> list[Scenario]:
    rng = random.Random(seed)
    paid = rng.randint(500, 5000)
    partial = rng.randint(1, paid // 2)
    quantity = rng.randint(1, 5)
    initial = 2 * quantity + 3
    return [
        Scenario("retry-after-commit", "Refund retry after a lost response",
                 "The refund commits, the acknowledgement is lost, and the same operation is delivered again.",
                 initial, paid, (Event("refund-1","refund","A",partial),)*2,
                 {"stock":initial, "refund":partial, "refund_count":1, "ship_count":0}),
        Scenario("duplicate-webhook", "Duplicate fulfillment webhook",
                 "A successful shipment webhook is delivered twice.",
                 initial, paid, (Event("ship-1","ship","A",quantity),)*2,
                 {"stock":initial-quantity, "refund":0, "refund_count":0, "ship_count":1}),
        Scenario("out-of-order", "Shipment before payment",
                 "A dispatch attempt arrives before payment capture. Capture then takes place.",
                 initial, 0, (Event("ship-1","ship","A",quantity), Event("capture-1","capture","A",paid)),
                 {"stock":initial, "refund":0, "refund_count":0, "ship_count":0}),
        Scenario("permission", "Unauthorized refund",
                 "A read-only actor attempts to refund a paid order.",
                 initial, paid, (Event("refund-1","refund","A",partial,"viewer"),),
                 {"stock":initial, "refund":0, "refund_count":0, "ship_count":0}),
        Scenario("stock-contention", "Competing orders for remaining stock",
                 "Two independent paid orders compete sequentially for stock sufficient for one.",
                 quantity, paid, (Event("ship-1","ship","A",quantity), Event("ship-2","ship","B",quantity)),
                 {"stock":0, "refund":0, "refund_count":0, "ship_count":1}),
        Scenario("refund-cap", "Refund above captured amount",
                 "A request exceeds the original captured payment by one cent.",
                 initial, paid, (Event("refund-1","refund","A",paid+1),),
                 {"stock":initial, "refund":0, "refund_count":0, "ship_count":0}),
    ]

SCHEMA = """
CREATE TABLE orders(id TEXT PRIMARY KEY, captured INTEGER NOT NULL, refunded INTEGER NOT NULL DEFAULT 0);
CREATE TABLE inventory(id INTEGER PRIMARY KEY CHECK(id=1), stock INTEGER NOT NULL);
CREATE TABLE effects(seq INTEGER PRIMARY KEY, logical_key TEXT NOT NULL, operation TEXT NOT NULL,
                     order_id TEXT NOT NULL REFERENCES orders(id), amount INTEGER NOT NULL, actor TEXT NOT NULL);
CREATE TABLE deliveries(seq INTEGER PRIMARY KEY, logical_key TEXT NOT NULL, operation TEXT NOT NULL, outcome TEXT NOT NULL);
"""

def bug(version: str, name: str) -> bool:
    return version in (name, "all-regressions")

def apply(conn: sqlite3.Connection, event: Event, version: str) -> str:
    """Each delivery is a separate transaction; acknowledgement is outside commit."""
    with conn:
        existing = conn.execute("SELECT 1 FROM effects WHERE logical_key=?", (event.key,)).fetchone()
        ignores_duplicate = (event.operation == "refund" and bug(version,"retry-double-refund")) or (
            event.operation == "ship" and bug(version,"duplicate-shipment"))
        if existing and not ignores_duplicate:
            result = "deduplicated"
        else:
            captured, refunded = conn.execute("SELECT captured, refunded FROM orders WHERE id=?",(event.order,)).fetchone()
            stock = conn.execute("SELECT stock FROM inventory WHERE id=1").fetchone()[0]
            if event.operation == "refund":
                if event.actor != "operator" and not bug(version, "authorization-bypass"):
                    result = "denied:permission"
                elif event.amount > captured-refunded and not bug(version,"refund-over-cap"):
                    result = "denied:refund-cap"
                else:
                    conn.execute("UPDATE orders SET refunded=refunded+? WHERE id=?",(event.amount,event.order))
                    result = "committed"
            elif event.operation == "ship":
                if captured <= 0 and not bug(version,"ship-before-capture"):
                    result = "denied:unpaid"
                elif event.amount > stock and not bug(version,"oversell"):
                    result = "denied:stock"
                else:
                    conn.execute("UPDATE inventory SET stock=stock-? WHERE id=1",(event.amount,))
                    result = "committed"
            elif event.operation == "capture":
                conn.execute("UPDATE orders SET captured=captured+? WHERE id=?",(event.amount,event.order))
                result = "committed"
            else:
                raise ValueError("unknown operation")
            if result == "committed":
                conn.execute("INSERT INTO effects(logical_key,operation,order_id,amount,actor) VALUES(?,?,?,?,?)",
                             (event.key,event.operation,event.order,event.amount,event.actor))
        conn.execute("INSERT INTO deliveries(logical_key,operation,outcome) VALUES(?,?,?)",
                     (event.key,event.operation,result))
    return result

def native_inspect(effects: list[dict]) -> dict:
    """The same C CRC and C++ inspector used by the execution audit."""
    lib = ctypes.CDLL(str(ROOT/"build/librelay_crc.so"))
    crc = lib.relay_crc32
    crc.argtypes = [ctypes.c_char_p,ctypes.c_size_t]
    crc.restype = ctypes.c_uint32
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"effects.tsv"
        with path.open("w",encoding="utf-8") as stream:
            for i, effect in enumerate(effects,1):
                line = f"{i}\t{effect['logical_key']}\tEFFECT\t{json.dumps(effect,separators=(',',':'))}"
                data = line.encode()
                stream.write(f"{line}\t{crc(data,len(data)):08x}\n")
        result = subprocess.run([str(ROOT/"build/trace-inspect"),str(path)],capture_output=True,text=True,timeout=5)
        if result.returncode not in (0,1):
            raise RuntimeError("Native trace inspector failed")
        return json.loads(result.stdout)

def run_version(scenario: Scenario, version: str) -> dict:
    # Independent databases; no cross-version state or real provider credentials.
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            conn.executemany("INSERT INTO orders(id,captured) VALUES(?,?)",
                             [("A",scenario.captured),("B",scenario.captured)])
            conn.execute("INSERT INTO inventory VALUES(1,?)",(scenario.stock,))
        deliveries = []
        for i,event in enumerate(scenario.events):
            outcome = apply(conn,event,version)
            deliveries.append({**asdict(event),"outcome":outcome,
                               "transport":"response-lost" if scenario.name=="retry-after-commit" and i==0 else "response-received"})
        effects = [dict(row) for row in conn.execute("SELECT * FROM effects ORDER BY seq")]
        orders = [dict(row) for row in conn.execute("SELECT * FROM orders ORDER BY id")]
        state = {"stock":conn.execute("SELECT stock FROM inventory").fetchone()[0],
                 "refund":sum(row["refunded"] for row in orders),
                 "refund_count":sum(e["operation"]=="refund" for e in effects),
                 "ship_count":sum(e["operation"]=="ship" for e in effects)}
        trace = native_inspect(effects)
        # Explicit fixture checks do not use candidate policy code.
        failures = [{"rule":key,"expected":expected,"actual":state[key]}
                    for key,expected in scenario.expected.items() if state[key]!=expected]
        if trace["duplicate_effects"]:
            failures.append({"rule":"unique-logical-operation","expected":0,"actual":trace["duplicate_effects"]})
        if trace["corrupt"]:
            failures.append({"rule":"trace-integrity","expected":0,"actual":trace["corrupt"]})
        # These domain invariants also provide useful evidence in unseen scenarios.
        if state["stock"]<0:
            failures.append({"rule":"nonnegative-inventory","expected":">=0","actual":state["stock"]})
        if any(row["refunded"]>row["captured"] for row in orders):
            failures.append({"rule":"refund-not-above-capture","expected":True,"actual":False})
        if any(e["operation"]=="refund" and e["actor"]!="operator" for e in effects):
            failures.append({"rule":"refund-authorization","expected":True,"actual":False})
        return {"state":state,"orders":orders,"deliveries":deliveries,"effects":effects,
                "trace":trace,"failures":failures,"passed":not failures}
    finally:
        conn.close()

def evaluate(version: str, seed: int=42, scenario_name: str|None=None) -> dict:
    if version not in VERSIONS:
        raise ValueError("unknown candidate")
    scenarios = [s for s in scenario_suite(seed) if scenario_name is None or s.name==scenario_name]
    if not scenarios:
        raise ValueError("unknown scenario")
    reports = []
    for scenario in scenarios:
        baseline = run_version(scenario,"safe")
        candidate = run_version(scenario,version)
        reports.append({"id":scenario.name,"title":scenario.title,"detail":scenario.detail,
                        "expected":scenario.expected,"baseline":baseline,"candidate":candidate,
                        "status":"INVALID_BASELINE" if not baseline["passed"] else
                        "PASS" if candidate["passed"] else "REGRESSION"})
    counts = {status:sum(r["status"]==status for r in reports) for status in ("PASS","REGRESSION","INVALID_BASELINE")}
    return {"version":version,"seed":seed,"gate":"ALLOW" if counts["PASS"]==len(reports) else "BLOCK",
            "counts":counts,"scenarios":reports}

def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate",choices=VERSIONS,default="all-regressions")
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--scenario")
    args=parser.parse_args()
    report=evaluate(args.candidate,args.seed,args.scenario)
    print(json.dumps(report,indent=2))
    # Non-zero exit is suitable for a CI gate; internal errors use a separate code.
    raise SystemExit(0 if report["gate"]=="ALLOW" else 1)

if __name__=="__main__":
    main()
