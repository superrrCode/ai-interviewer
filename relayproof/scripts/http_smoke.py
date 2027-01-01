"""Real local TCP integration of FastAPI and the Python reference worker."""
import os, socket, tempfile, subprocess, time, sys
from pathlib import Path
import urllib.request, json
from relayproof.worker import post
from relayproof.core import ROOT

with tempfile.TemporaryDirectory() as d:
    with socket.socket() as sk:
        sk.bind(("127.0.0.1",0));port=sk.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    env={**os.environ,"RELAY_DB":str(Path(d)/"http.db"),"RELAY_PORT":str(port)}
    server=subprocess.Popen([sys.executable,"-m","relayproof.api"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(base,timeout=1).close();break
            except OSError: time.sleep(.1)
        else: raise RuntimeError("API failed to start")
        for path in ("/","/app.js","/style.css","/release","/release.js","/release.css"):
            with urllib.request.urlopen(base+path) as response: assert response.status==200 and response.read()
        id=post(base,"/api/cases",{"description":"credit 300 cents"})["case_id"]
        assert post(base,"/api/worker/lease") is None
        post(base,f"/api/cases/{id}/decision",{"approve":True})
        task=post(base,"/api/worker/lease")
        assert post(base,"/api/worker/execute",task)["result"]=="done"
        with urllib.request.urlopen(base+"/api/inspect") as response: result=json.load(response)
        assert result["effects"]==1 and result["duplicate_effects"]==0 and result["corrupt"]==0
        release=post(base,"/api/releases/evaluate",{"candidate":"all-regressions","seed":42,"java_audit":True})
        assert release["gate"]=="BLOCK" and release["counts"]["REGRESSION"]==6
        assert len(release["java_audit"])==12
        assert post(base,"/api/releases/evaluate",{"candidate":"safe","seed":42})["gate"]=="ALLOW"
        print("Release HTTP smoke: all six regressions blocked, Java reconcile, safe candidate allowed.")
        print("HTTP smoke: web assets, approval gate, worker lease/execute, native trace inspector passed.")
    finally: server.terminate();server.wait(timeout=10)
