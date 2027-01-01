"""Durable state machine and transactional simulated side effects."""
from __future__ import annotations
import ctypes, json, sqlite3, time, uuid
from pathlib import Path
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
POLICIES = [
    {"id":"P-01","title":"Low-value store credit","text":"Store credit up to 500 cents requires an explicit human approval. All amounts are integer cents."},
    {"id":"P-02","title":"Support escalation","text":"Escalation opens a support ticket. This reversible action may execute automatically."},
    {"id":"P-03","title":"Protected operations","text":"Transfers, deletion, account changes, refunds above the cap, and all unlisted tools are denied."},
]
class Conflict(Exception): pass
class Store:
    def __init__(self, path: str, clock=time.time, lease_seconds=10):
        self.path=str(path); self.clock=clock; self.lease_seconds=lease_seconds
        lib=ctypes.CDLL(str(ROOT/"build/librelay_crc.so"))
        self.crc=lib.relay_crc32; self.crc.argtypes=[ctypes.c_char_p,ctypes.c_size_t]; self.crc.restype=ctypes.c_uint32
        with self.tx() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, description TEXT NOT NULL,
             action TEXT NOT NULL, cents INTEGER NOT NULL, policy TEXT NOT NULL,
             state TEXT NOT NULL, scenario TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs(case_id TEXT PRIMARY KEY REFERENCES cases(id),
             state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, token TEXT,
             expires REAL, available REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS effects(case_id TEXT PRIMARY KEY REFERENCES cases(id),
             action TEXT NOT NULL, cents INTEGER NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,
             case_id TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL);
            """)
    @contextmanager
    def tx(self):
        c=sqlite3.connect(self.path,timeout=15,isolation_level=None)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA journal_mode=WAL")
        c.execute("BEGIN IMMEDIATE")
        try:
            yield c; c.commit()
        except BaseException:
            c.rollback(); raise
        finally: c.close()
    def event(self,c,id,kind,**data):
        c.execute("INSERT INTO events(case_id,kind,data) VALUES(?,?,?)",
                  (id,kind,json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(",",":"))))
    def submit(self,description,action,cents,scenario):
        id=uuid.uuid4().hex[:16]; now=self.clock()
        if action=="credit" and type(cents) is int and 0<cents<=500: state,policy="approval","P-01"
        elif action=="escalate" and cents==0: state,policy="queued","P-02"
        else: state,policy="denied","P-03"
        with self.tx() as c:
            c.execute("INSERT INTO cases VALUES(?,?,?,?,?,?,?,?)",(id,description,action,cents,policy,state,scenario,now))
            self.event(c,id,"PROPOSED",action=action,cents=cents)
            self.event(c,id,state.upper(),policy=policy)
            if state=="queued": c.execute("INSERT INTO jobs(case_id,state,available) VALUES(?,'queued',?)",(id,now))
        return id
    def decide(self,id,approve):
        with self.tx() as c:
            row=c.execute("SELECT state FROM cases WHERE id=?",(id,)).fetchone()
            if row is None or row["state"]!="approval": raise Conflict("No pending approval")
            state="queued" if approve else "denied"
            c.execute("UPDATE cases SET state=? WHERE id=?",(state,id))
            self.event(c,id,"APPROVED" if approve else "REJECTED")
            if approve: c.execute("INSERT INTO jobs(case_id,state,available) VALUES(?,'queued',?)",(id,self.clock()))
    def lease(self):
        now=self.clock()
        with self.tx() as c:
            # Reconcile expired leases. An already persisted effect can be safely acknowledged.
            expired=c.execute("SELECT case_id,attempts FROM jobs WHERE state='leased' AND expires<=?",(now,)).fetchall()
            for row in expired:
                id=row["case_id"]
                if c.execute("SELECT 1 FROM effects WHERE case_id=?",(id,)).fetchone():
                    self._finish(c,id,"RECOVERED")
                elif row["attempts"]>=3: self._dead(c,id,"lease budget exhausted")
                else:
                    c.execute("UPDATE jobs SET state='queued',token=NULL,expires=NULL,available=? WHERE case_id=?",(now,id))
                    c.execute("UPDATE cases SET state='queued' WHERE id=?",(id,))
                    self.event(c,id,"LEASE_EXPIRED")
            row=c.execute("""SELECT case_id,attempts FROM jobs WHERE state='queued' AND available<=?
                ORDER BY available,case_id LIMIT 1""",(now,)).fetchone()
            if row is None: return None
            id=row["case_id"]; token=uuid.uuid4().hex
            c.execute("UPDATE jobs SET state='leased',attempts=attempts+1,token=?,expires=? WHERE case_id=?",
                      (token,now+self.lease_seconds,id))
            c.execute("UPDATE cases SET state='leased' WHERE id=?",(id,))
            self.event(c,id,"LEASED",attempt=row["attempts"]+1)
            return {"case_id":id,"token":token,"attempt":row["attempts"]+1}
    def _validate(self,c,id,token):
        row=c.execute("""SELECT j.*,k.action,k.cents,k.scenario FROM jobs j JOIN cases k ON j.case_id=k.id
                         WHERE j.case_id=?""",(id,)).fetchone()
        if row is None or row["state"]!="leased" or row["token"]!=token or row["expires"]<=self.clock():
            raise Conflict("Invalid or expired lease")
        return row
    def _dead(self,c,id,reason):
        c.execute("UPDATE jobs SET state='dead',token=NULL,expires=NULL WHERE case_id=?",(id,))
        c.execute("UPDATE cases SET state='dead' WHERE id=?",(id,))
        self.event(c,id,"DEAD",reason=reason)
    def _finish(self,c,id,kind="DONE"):
        c.execute("UPDATE jobs SET state='done',token=NULL,expires=NULL WHERE case_id=?",(id,))
        c.execute("UPDATE cases SET state='done' WHERE id=?",(id,))
        self.event(c,id,kind)
    def execute(self,id,token):
        with self.tx() as c:
            row=self._validate(c,id,token)
            if c.execute("SELECT 1 FROM effects WHERE case_id=?",(id,)).fetchone():
                self.event(c,id,"DEDUPLICATED"); self._finish(c,id); return {"result":"done"}
            if row["scenario"]=="always_fail" or (row["scenario"]=="retry" and row["attempts"]==1):
                if row["attempts"]>=3: self._dead(c,id,"simulated unavailable tool")
                else:
                    c.execute("UPDATE jobs SET state='queued',token=NULL,expires=NULL,available=? WHERE case_id=?",
                              (self.clock()+min(2**(row["attempts"]-1),4),id))
                    c.execute("UPDATE cases SET state='queued' WHERE id=?",(id,))
                    self.event(c,id,"RETRY",attempt=row["attempts"])
                return {"result":"failed"}
            # The effect and event are atomic. It is a simulated internal ledger, never a payment.
            c.execute("INSERT INTO effects VALUES(?,?,?,?)",(id,row["action"],row["cents"],self.clock()))
            self.event(c,id,"EFFECT",action=row["action"],cents=row["cents"])
        if row["scenario"]=="crash": return {"result":"simulated_crash_before_ack"}
        with self.tx() as c:
            self._validate(c,id,token); self._finish(c,id)
        return {"result":"done"}
    def snapshot(self):
        with self.tx() as c:
            return {"cases":[dict(r) for r in c.execute("SELECT * FROM cases ORDER BY created DESC,id LIMIT 100")],
                    "events":[dict(r) for r in c.execute("SELECT * FROM events ORDER BY seq DESC LIMIT 200")],
                    "counts":{r[0]:r[1] for r in c.execute("SELECT state,COUNT(*) FROM cases GROUP BY state")},
                    "effects":c.execute("SELECT COUNT(*) FROM effects").fetchone()[0]}
    def export(self):
        with self.tx() as c:
            lines=[]
            for r in c.execute("SELECT * FROM events ORDER BY seq"):
                prefix=f'{r["seq"]}\t{r["case_id"]}\t{r["kind"]}\t{r["data"]}'
                b=prefix.encode("utf-8"); lines.append(f"{prefix}\t{self.crc(b,len(b)):08x}")
            return "\n".join(lines)+("\n" if lines else "")
