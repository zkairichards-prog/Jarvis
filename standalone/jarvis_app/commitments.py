"""Local commitments with explicit completion and one-time due reminders."""
import time

class Commitments:
    def __init__(self,store):
        self.store=store
        with store.db:
            store.db.execute("""CREATE TABLE IF NOT EXISTS commitments(
              id TEXT PRIMARY KEY, text TEXT NOT NULL, due REAL, state TEXT NOT NULL,
              notified INTEGER NOT NULL DEFAULT 0)""")
    def add(self,text,due=None):
        import uuid
        if not text.strip() or len(text)>500: raise ValueError("Use a short commitment.")
        key=uuid.uuid4().hex
        with self.store.db:
            self.store.db.execute("INSERT INTO commitments(id,text,due,state) VALUES (?,?,?,'open')",
                                  (key,text.strip(),due))
        return key
    def list(self):
        return [dict(r) for r in self.store.db.execute("SELECT * FROM commitments ORDER BY due IS NULL,due")]
    def complete(self,key):
        with self.store.db:
            self.store.db.execute("UPDATE commitments SET state='done' WHERE id=?",(key,))
    def due(self,now=None):
        now=time.time() if now is None else now
        with self.store.db:
            self.store.db.execute("BEGIN IMMEDIATE")
            rows=self.store.db.execute("SELECT * FROM commitments WHERE state='open' AND notified=0 AND due<=?",(now,)).fetchall()
            self.store.db.executemany("UPDATE commitments SET notified=1 WHERE id=?",[(r["id"],) for r in rows])
        return [dict(r) for r in rows]
