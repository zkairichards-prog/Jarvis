"""Local transactional state. No legacy discovery or migration."""
import json
import sqlite3
import time
import uuid
from pathlib import Path

class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "jarvis.sqlite3")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS memory(id TEXT PRIMARY KEY, text TEXT NOT NULL, scope TEXT NOT NULL, created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, goal TEXT NOT NULL, state TEXT NOT NULL,
          checkpoint TEXT NOT NULL DEFAULT '', result TEXT NOT NULL DEFAULT '', updated REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS ledger(id TEXT PRIMARY KEY, job TEXT NOT NULL, state TEXT NOT NULL, detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS routines(id TEXT PRIMARY KEY, goal TEXT NOT NULL, interval INTEGER NOT NULL,
          next REAL NOT NULL, enabled INTEGER NOT NULL DEFAULT 0);
        """)
        with self.db:
            self.db.execute("UPDATE jobs SET state='paused', updated=? WHERE state IN ('running','waiting','queued')", (time.time(),))
            self.db.execute("UPDATE ledger SET state='uncertain' WHERE state='pending'")

    def close(self): self.db.close()
    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default
    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key,json.dumps(value)))
    def remember(self, text, scope="general"):
        if not text.strip() or len(text)>2000: raise ValueError("Memory must contain 1–2000 characters")
        ident = uuid.uuid4().hex
        with self.db: self.db.execute("INSERT INTO memory VALUES (?,?,?,?)",(ident,text.strip(),scope,time.time()))
        return ident
    def memories(self, query="", scope="general", limit=12):
        words = set(query.casefold().split())
        rows = self.db.execute("SELECT * FROM memory WHERE scope=? ORDER BY created DESC",(scope,)).fetchall()
        ranked = [(len(words & set(r["text"].casefold().split())),dict(r)) for r in rows]
        return [r for score,r in sorted(ranked,key=lambda x:x[0],reverse=True) if score or not words][:limit]
    def forget(self, ident):
        with self.db: self.db.execute("DELETE FROM memory WHERE id=?",(ident,))
    def enqueue(self, goal):
        if not goal.strip() or len(goal)>4000: raise ValueError("Invalid job")
        ident=uuid.uuid4().hex
        with self.db: self.db.execute("INSERT INTO jobs(id,goal,state,updated) VALUES (?,?,'queued',?)",(ident,goal,time.time()))
        return ident
    def jobs(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM jobs ORDER BY updated DESC")]
    def transition(self, ident, expected, state, checkpoint="", result=""):
        allowed={"queued":{"running","cancelled","paused"},"running":{"paused","cancelled","completed","failed","waiting"},
                 "paused":{"queued","cancelled"},"waiting":{"paused","cancelled"}}
        if state not in allowed.get(expected,set()): raise ValueError("Invalid transition")
        with self.db:
            cur=self.db.execute("UPDATE jobs SET state=?,checkpoint=?,result=?,updated=? WHERE id=? AND state=?",
                                (state,checkpoint,result,time.time(),ident,expected))
        return cur.rowcount == 1
    def intent(self, ident, job, detail):
        with self.db:
            try: self.db.execute("INSERT INTO ledger VALUES (?,?,'pending',?)",(ident,job,detail))
            except sqlite3.IntegrityError: raise ValueError("Action already recorded; review its outcome") from None
    def resolve(self, ident, verified):
        with self.db: self.db.execute("UPDATE ledger SET state=? WHERE id=? AND state='pending'",("verified" if verified else "uncertain",ident))
    def routine(self, goal, interval, now=None):
        if interval < 60: raise ValueError("Minimum interval is 60 seconds")
        ident=uuid.uuid4().hex
        with self.db: self.db.execute("INSERT INTO routines VALUES (?,?,?,?,0)",(ident,goal,interval,(now or time.time())+interval))
        return ident
    def enable_routine(self, ident, enabled):
        with self.db: self.db.execute("UPDATE routines SET enabled=? WHERE id=?",(int(enabled),ident))
    def due(self, now=None):
        now=time.time() if now is None else now
        made=[]
        with self.db:
            for r in self.db.execute("SELECT * FROM routines WHERE enabled=1 AND next<=?",(now,)).fetchall():
                ident=uuid.uuid4().hex
                self.db.execute("INSERT INTO jobs(id,goal,state,updated) VALUES (?,?,'queued',?)",(ident,r["goal"],now))
                self.db.execute("UPDATE routines SET next=? WHERE id=?",(now+r["interval"],r["id"]))
                made.append(ident)
        return made
