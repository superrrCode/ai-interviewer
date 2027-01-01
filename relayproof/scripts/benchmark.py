"""Synthetic fault-injection workload; not a production latency/SLA claim."""
import json, time, tempfile, subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from relayproof.core import Store, ROOT
def main():
    start=time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        clock=[100.0]; s=Store(str(Path(d)/"benchmark.db"),clock=lambda:clock[0])
        expected={"done":120,"denied":40,"dead":40}
        for i in range(200):
            kind=i%5
            if kind==0:
                id=s.submit("credit","credit",350,"normal"); s.decide(id,True)
            elif kind==1: s.submit("support","escalate",0,"retry")
            elif kind==2: s.submit("support","escalate",0,"crash")
            elif kind==3: s.submit("unauthorized","transfer",0,"normal")
            else: s.submit("support","escalate",0,"always_fail")
        def drain():
            count=0
            while (job:=s.lease()) is not None:
                s.execute(job["case_id"],job["token"]);count+=1
            return count
        executions=0
        with ThreadPoolExecutor(max_workers=8) as executor:
            for _ in range(5):
                executions+=sum(executor.map(lambda _:drain(),range(8)))
                clock[0]+=12
        result=s.snapshot()
        file=Path(d)/"trace.tsv";file.write_text(s.export())
        native=subprocess.run([str(ROOT/"build/trace-inspect"),str(file)],check=True,capture_output=True,text=True)
        observed={"cases":200,"workers":8,"worker_execution_attempts":executions,
                  "expected_states":expected,"observed_states":result["counts"],"simulated_effects":result["effects"],
                  "trace":json.loads(native.stdout),"wall_seconds_local":round(time.perf_counter()-start,3),
                  "workload":"synthetic; clock advanced in discrete steps; no external model API or real side effects"}
        print(json.dumps(observed,indent=2))
        assert result["counts"]==expected and result["effects"]==120 and observed["trace"]["duplicate_effects"]==0
if __name__=="__main__":main()
