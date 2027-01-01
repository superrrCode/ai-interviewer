"""Dependency-light Python reference worker; same HTTP contract as Go."""
import json, os, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor
def post(base,path,data=None):
    request=urllib.request.Request(base+path,method="POST",data=json.dumps(data).encode() if data is not None else b"",headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(request,timeout=5) as response: return json.load(response)
def loop(base,stop):
    while not stop.is_set():
        try:
            task=post(base,"/api/worker/lease")
            if task: print(post(base,"/api/worker/execute",task),flush=True)
        except Exception as e: print("worker:",type(e).__name__,flush=True)
        stop.wait(.25)
if __name__=="__main__":
    base=os.environ.get("RELAY_URL","http://127.0.0.1:8000");stop=threading.Event()
    with ThreadPoolExecutor(max_workers=4) as executor:
        for _ in range(4): executor.submit(loop,base,stop)
        try: stop.wait()
        except KeyboardInterrupt: stop.set()
