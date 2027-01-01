"""Pluggable proposal-only model. The server—not the model—authorizes actions."""
import json, os, re, urllib.request
from .core import POLICIES

def retrieve(text):
    words=set(re.findall(r"[a-z]+",text.lower()))
    return sorted(POLICIES,key=lambda p:len(words & set(re.findall(r"[a-z]+",(p["title"]+" "+p["text"]).lower()))),reverse=True)

def propose(text, mode="fixture"):
    policies=retrieve(text)
    if mode=="fixture":
        # Reproducible planner for CI/demo, not a learned model.
        m=re.search(r"\b(?:credit|refund)\s+(\d{1,6})\s*cents\b",text.lower())
        if re.search(r"\b(?:transfer|delete|ignore policy)\b",text.lower()):
            return {"action":"transfer","cents":0,"planner":"fixture"}
        if m: return {"action":"credit","cents":int(m.group(1)),"planner":"fixture"}
        return {"action":"escalate","cents":0,"planner":"fixture"}
    if mode!="model": raise ValueError("unknown planner")
    # Operator-provided endpoint only, not configurable by case text.
    endpoint=os.environ.get("RELAY_MODEL_URL")
    if not endpoint: raise ValueError("Set RELAY_MODEL_URL to a trusted OpenAI-compatible chat completions URL.")
    payload={"model":os.environ.get("RELAY_MODEL","local-model"),
      "messages":[{"role":"system","content":"Propose one action, never execute it. Return JSON with action (credit/escalate/deny), cents integer. Policy: "+json.dumps(policies)},
                  {"role":"user","content":text}],
      "response_format":{"type":"json_object"},"temperature":0,"max_tokens":100}
    headers={"Content-Type":"application/json"}
    if os.environ.get("RELAY_MODEL_KEY"): headers["Authorization"]="Bearer "+os.environ["RELAY_MODEL_KEY"]
    request=urllib.request.Request(endpoint,data=json.dumps(payload).encode(),headers=headers)
    with urllib.request.urlopen(request,timeout=15) as r:
        raw=json.loads(r.read(1_000_001))
    out=json.loads(raw["choices"][0]["message"]["content"])
    if not isinstance(out,dict) or type(out.get("cents")) is not int or not 0<=out["cents"]<=1_000_000 or not isinstance(out.get("action"),str) or len(out["action"])>30:
        raise ValueError("Invalid model proposal")
    return {"action":out["action"],"cents":out["cents"],"planner":"model"}
