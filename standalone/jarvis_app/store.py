"""Local transactional state, bounded retrieval and durable scheduled drafts."""
import json
import logging
import re
import sqlite3
import time
import uuid
from pathlib import Path

class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "jarvis.sqlite3", timeout=5)
        self.db.row_factory = sqlite3.Row
        self._memory_cache={}
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS memory(id TEXT PRIMARY KEY,text TEXT NOT NULL,scope TEXT NOT NULL,created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,goal TEXT NOT NULL,state TEXT NOT NULL,
          checkpoint TEXT NOT NULL DEFAULT '',result TEXT NOT NULL DEFAULT '',updated REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS ledger(id TEXT PRIMARY KEY,job TEXT NOT NULL,state TEXT NOT NULL,detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS routines(id TEXT PRIMARY KEY,goal TEXT NOT NULL,interval INTEGER NOT NULL,
          next REAL NOT NULL,enabled INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS job_events(seq INTEGER PRIMARY KEY AUTOINCREMENT,job TEXT NOT NULL,kind TEXT NOT NULL,detail TEXT NOT NULL,at REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS job_events_job ON job_events(job,seq);
        CREATE TABLE IF NOT EXISTS conversation(seq INTEGER PRIMARY KEY AUTOINCREMENT,role TEXT NOT NULL,text TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skills(id TEXT PRIMARY KEY,name TEXT NOT NULL,description TEXT NOT NULL,steps TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY,text TEXT NOT NULL,due REAL NOT NULL,state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS dependencies(child TEXT PRIMARY KEY,parent TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS occurrences(id TEXT PRIMARY KEY,routine TEXT NOT NULL,job TEXT NOT NULL,scheduled REAL NOT NULL);
        """)
        with self.db:
            self.db.execute("UPDATE jobs SET state='paused', updated=? WHERE state IN ('running','waiting','queued')", (time.time(),))
            self.db.execute("UPDATE ledger SET state='uncertain' WHERE state='pending'")

    def close(self): self.db.close()
    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if row is None: return default
        try:
            value=json.loads(row[0])
            # Settings are typed by their caller's default. Reject wrong types,
            # including bool for integer settings, without modifying the database.
            if default is not None and type(value) is not type(default):
                raise ValueError("Unexpected setting type")
            return value
        except (ValueError,TypeError,UnicodeError,RecursionError):
            logging.warning("Invalid setting %s; using default (original retained)",key)
            return default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))

    def remember(self, text, scope="general"):
        if not text.strip() or len(text)>2000: raise ValueError("Memory must contain 1–2000 characters")
        ident = uuid.uuid4().hex
        with self.db:
            self.db.execute("INSERT INTO memory VALUES (?,?,?,?)",(ident,text.strip(),scope,time.time()))
        self._memory_cache.clear()
        return ident

    def memories(self, query="", scope="general", limit=12):
        words = set(re.findall(r"\w+",query.casefold()))
        if scope not in self._memory_cache:
            rows = self.db.execute("SELECT * FROM memory WHERE scope=? ORDER BY created DESC LIMIT 5000",(scope,)).fetchall()
            self._memory_cache[scope]=[(set(re.findall(r"\w+",r["text"].casefold())),dict(r)) for r in rows]
        ranked = [(len(words & tokens),row) for tokens,row in self._memory_cache[scope]]
        return [dict(r) for score,r in sorted(ranked,key=lambda x:x[0],reverse=True) if score or not words][:limit]

    def forget(self, ident):
        with self.db: self.db.execute("DELETE FROM memory WHERE id=?",(ident,))
        self._memory_cache.clear()

    def edit_memory(self, ident, text):
        if not text.strip() or len(text)>2000: raise ValueError("Memory must contain 1–2000 characters")
        with self.db:
            cur=self.db.execute("UPDATE memory SET text=? WHERE id=?",(text.strip(),ident))
            if not cur.rowcount: raise ValueError("Memory not found.")
        self._memory_cache.clear()

    def export_memory(self):
        return [dict(r) for r in self.db.execute("SELECT id,text,scope,created FROM memory ORDER BY created")]

    def event(self,job,kind,detail):
        with self.db:
            self.db.execute("INSERT INTO job_events(job,kind,detail,at) VALUES (?,?,?,?)",
                            (job,kind[:40],detail[:500],time.time()))

    def events(self,job):
        return [dict(r) for r in self.db.execute("SELECT * FROM job_events WHERE job=? ORDER BY seq LIMIT 200",(job,))]

    def conversation(self,limit=12):
        rows=self.db.execute("SELECT role,text FROM conversation ORDER BY seq DESC LIMIT ?",(limit,)).fetchall()
        return [{"role":r["role"],"content":r["text"]} for r in reversed(rows)]

    def record_turn(self,question,answer):
        with self.db:
            self.db.executemany("INSERT INTO conversation(role,text) VALUES (?,?)",
                [("user",question[:4000]),("assistant",answer[:12000])])
            self.db.execute("DELETE FROM conversation WHERE seq NOT IN (SELECT seq FROM conversation ORDER BY seq DESC LIMIT 12)")

    def clear_conversation(self):
        with self.db: self.db.execute("DELETE FROM conversation")

    def save_skill(self,name,description,steps,ident=None):
        from .skills import validate
        name,description,steps=validate(name,description,steps)
        ident=ident or uuid.uuid4().hex
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO skills VALUES (?,?,?,?)",(ident,name,description,steps))
        return ident

    def skills(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM skills ORDER BY name")]

    def delete_skill(self,ident):
        with self.db: self.db.execute("DELETE FROM skills WHERE id=?",(ident,))

    def remind(self,text,due):
        if not text.strip() or len(text)>500: raise ValueError("Use a short reminder.")
        ident=uuid.uuid4().hex
        with self.db: self.db.execute("INSERT INTO reminders VALUES (?,?,?,'pending')",(ident,text.strip(),due))
        return ident

    def reminders(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM reminders ORDER BY due")]

    def claim_reminders(self,now=None):
        now=time.time() if now is None else now
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows=self.db.execute("SELECT * FROM reminders WHERE state='pending' AND due<=?",(now,)).fetchall()
            self.db.executemany("UPDATE reminders SET state='delivered' WHERE id=?",[(r["id"],) for r in rows])
        return [dict(r) for r in rows]

    def dismiss_reminder(self,ident):
        with self.db: self.db.execute("UPDATE reminders SET state='dismissed' WHERE id=?",(ident,))

    def enqueue(self, goal):
        if not goal.strip() or len(goal)>4000: raise ValueError("Enter a task of 1–4000 characters.")
        ident=uuid.uuid4().hex
        with self.db:
            self.db.execute("INSERT INTO jobs(id,goal,state,updated) VALUES (?,?,'queued',?)",(ident,goal,time.time()))
        return ident

    def jobs(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM jobs ORDER BY updated DESC")]

    def job(self, ident):
        row=self.db.execute("SELECT * FROM jobs WHERE id=?",(ident,)).fetchone()
        if not row: raise ValueError("Job not found.")
        return dict(row)

    def followup(self,parent,goal):
        self.job(parent)
        if not goal.strip() or len(goal)>4000: raise ValueError("Enter a follow-up task of 1–4000 characters.")
        ident=uuid.uuid4().hex
        with self.db:
            self.db.execute("INSERT INTO jobs(id,goal,state,checkpoint,updated) VALUES (?,?,'waiting','Waiting for parent task',?)",(ident,goal,time.time()))
            self.db.execute("INSERT INTO dependencies VALUES (?,?)",(ident,parent))
        return ident

    def release_followups(self):
        """Release one-shot draft successors only on recorded successful completion.
        Failed/cancelled parents never silently trigger successors."""
        with self.db:
            self.db.execute("UPDATE jobs SET state='paused',checkpoint='Parent failed or cancelled; review required',updated=? WHERE state='waiting' AND id IN (SELECT d.child FROM dependencies d JOIN jobs p ON p.id=d.parent WHERE p.state IN ('failed','cancelled'))",(time.time(),))
            self.db.execute("UPDATE jobs SET state='queued',checkpoint='Parent completed; ready for draft',updated=? WHERE state='waiting' AND id IN (SELECT d.child FROM dependencies d JOIN jobs p ON p.id=d.parent WHERE p.state='completed')",(time.time(),))

    def can_resume(self,ident):
        row=self.db.execute("SELECT p.state FROM dependencies d JOIN jobs p ON p.id=d.parent WHERE d.child=?",(ident,)).fetchone()
        return row is None or row[0]=="completed"

    def parent_result(self,ident):
        row=self.db.execute("SELECT p.result FROM dependencies d JOIN jobs p ON p.id=d.parent WHERE d.child=? AND p.state='completed'",(ident,)).fetchone()
        return row[0][:4000] if row else ""

    def queued(self):
        row=self.db.execute("SELECT id FROM jobs WHERE state='queued' ORDER BY updated LIMIT 1").fetchone()
        return row[0] if row else None

    def transition(self, ident, expected, state, checkpoint="", result=""):
        allowed={"queued":{"running","cancelled","paused"},"running":{"paused","cancelled","completed","failed","waiting"},
                 "paused":{"queued","cancelled"},"waiting":{"paused","cancelled"}}
        if state not in allowed.get(expected,set()): raise ValueError("Invalid transition")
        with self.db:
            cur=self.db.execute("UPDATE jobs SET state=?,checkpoint=?,result=?,updated=? WHERE id=? AND state=?",
                                (state,checkpoint,result,time.time(),ident,expected))
        return cur.rowcount == 1

    def progress(self,ident,text):
        with self.db:
            self.db.execute("UPDATE jobs SET checkpoint=?,updated=? WHERE id=? AND state='running'",(text[:120],time.time(),ident))

    def checkpoint(self, ident, result):
        with self.db:
            self.db.execute("UPDATE jobs SET checkpoint='Generating response',result=?,updated=? WHERE id=? AND state='running'",
                            (result[-60000:],time.time(),ident))

    def intent(self, ident, job, detail):
        with self.db:
            try: self.db.execute("INSERT INTO ledger VALUES (?,?,'pending',?)",(ident,job,detail))
            except sqlite3.IntegrityError: raise ValueError("Action already recorded; review its outcome") from None

    def resolve(self, ident, verified):
        with self.db:
            self.db.execute("UPDATE ledger SET state=? WHERE id=? AND state='pending'",("verified" if verified else "uncertain",ident))

    def routine(self, goal, interval, now=None):
        if not goal.strip() or len(goal)>4000: raise ValueError("Invalid routine goal")
        if interval < 60 or interval > 31536000: raise ValueError("Choose an interval from one minute to one year")
        ident=uuid.uuid4().hex
        with self.db:
            self.db.execute("INSERT INTO routines VALUES (?,?,?,?,0)",(ident,goal,interval,(time.time() if now is None else now)+interval))
        return ident

    def routines(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM routines ORDER BY next")]

    def enable_routine(self, ident, enabled, now=None):
        now=time.time() if now is None else now
        with self.db:
            self.db.execute("UPDATE routines SET enabled=?,next=CASE WHEN ? THEN ?+interval ELSE next END WHERE id=?",
                            (int(enabled),int(enabled),now,ident))

    def remove_routine(self, ident):
        with self.db: self.db.execute("DELETE FROM routines WHERE id=?",(ident,))

    def due(self, now=None):
        now=time.time() if now is None else now
        made=[]
        # The same occurrence can never create two jobs, including across restart.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for r in self.db.execute("SELECT * FROM routines WHERE enabled=1 AND next<=?",(now,)).fetchall():
                occurrence=r["id"]+":"+str(r["next"])
                ident=uuid.uuid4().hex
                cur=self.db.execute("INSERT OR IGNORE INTO occurrences VALUES (?,?,?,?)",
                                    (occurrence,r["id"],ident,r["next"]))
                if cur.rowcount:
                    self.db.execute("INSERT INTO jobs(id,goal,state,updated) VALUES (?,?,'queued',?)",(ident,r["goal"],now))
                    made.append(ident)
                self.db.execute("UPDATE routines SET next=? WHERE id=?",(now+r["interval"],r["id"]))
        return made
