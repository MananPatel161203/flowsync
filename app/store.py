import json
import sqlite3
import time
import uuid
from pathlib import Path
from contextlib import contextmanager

MAX_ATTEMPTS = 3
SYSTEMS = {"orders": "Order management", "payments": "Payment gateway", "inventory": "Inventory system"}

class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def init(self):
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY, external_id TEXT NOT NULL, source TEXT NOT NULL,
                payload TEXT NOT NULL, mode TEXT NOT NULL, status TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL,
                updated_at REAL NOT NULL, next_at REAL NOT NULL, error TEXT,
                completed_at REAL, UNIQUE(source, external_id)
            );
            CREATE INDEX IF NOT EXISTS queue_idx ON events(status,next_at);
            CREATE TABLE IF NOT EXISTS deliveries (
                event_id TEXT PRIMARY KEY REFERENCES events(id), payload TEXT NOT NULL,
                delivered_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL REFERENCES events(id),
                status TEXT NOT NULL, detail TEXT NOT NULL, timestamp REAL NOT NULL
            );
            ''')

    @staticmethod
    def log(db, event_id, status, detail, now):
        db.execute('INSERT INTO history(event_id,status,detail,timestamp) VALUES (?,?,?,?)', (event_id,status,detail,now))

    def _submit(self, db, source, external_id, payload, mode='normal'):
        now = time.time()
        old = db.execute('SELECT * FROM events WHERE source=? AND external_id=?', (source, external_id)).fetchone()
        if old:
            return dict(old), False
        eid = str(uuid.uuid4())
        db.execute("INSERT INTO events(id,external_id,source,payload,mode,status,created_at,updated_at,next_at) VALUES (?,?,?,?,?,'queued',?,?,?)", (eid,external_id,source,json.dumps(payload),mode,now,now,now))
        self.log(db,eid,'queued','Accepted by integration API',now)
        return dict(db.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()), True

    def submit(self, source, external_id, payload, mode='normal'):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            return self._submit(db, source, external_id, payload, mode)

    def submit_bulk(self, events):
        # One transaction: all new events are committed or rolled back together.
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            return [self._submit(db, **event) for event in events]

    def process_one(self, now=None):
        now = time.time() if now is None else now
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT * FROM events WHERE status IN ('queued','retrying') AND next_at<=? ORDER BY next_at,created_at LIMIT 1",(now,)).fetchone()
            if not row:
                return False
            event = dict(row)
            eid, attempt = event['id'], event['attempts']+1
            fail = event['mode']=='permanent' or (event['mode']=='transient' and attempt==1)
            if fail:
                status = 'failed' if attempt>=MAX_ATTEMPTS else 'retrying'
                error = 'Simulated downstream service unavailable'
                db.execute('UPDATE events SET status=?,attempts=?,updated_at=?,next_at=?,error=? WHERE id=?',(status,attempt,now,now+2**(attempt-1),error,eid))
                self.log(db,eid,status,f'Attempt {attempt}: {error}',now)
            else:
                original = json.loads(event['payload'])
                normalized = {'reference':event['external_id'],'system':event['source'],'amount_cents':original['amount_cents'],'currency':original['currency'].upper(),'customer':original['customer'].strip()}
                db.execute('INSERT OR IGNORE INTO deliveries VALUES (?,?,?)',(eid,json.dumps(normalized),now))
                db.execute("UPDATE events SET status='success',attempts=?,updated_at=?,completed_at=?,error=NULL WHERE id=?",(attempt,now,now,eid))
                self.log(db,eid,'success',f'Attempt {attempt}: normalized record delivered to local sink',now)
            return True

    def replay(self, eid):
        now=time.time()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT status FROM events WHERE id=?',(eid,)).fetchone()
            if not row: return 'missing'
            if row['status']!='failed': return 'conflict'
            db.execute("UPDATE events SET status='queued',attempts=0,mode='normal',updated_at=?,next_at=?,error=NULL WHERE id=?",(now,now,eid))
            self.log(db,eid,'queued','Operator replay: simulated downstream restored',now)
            return 'ok'

    def list_events(self, status=None, source=None, limit=100, search=None, offset=0):
        clauses=[]; params=[]
        if status: clauses.append('status=?'); params.append(status)
        if source: clauses.append('source=?'); params.append(source)
        if search:
            # Escape LIKE wildcards so search is literal, not a pattern.
            literal = search.replace('!', '!!').replace('%', '!%').replace('_', '!_')
            clauses.append("(external_id LIKE ? ESCAPE '!' OR id LIKE ? ESCAPE '!')")
            params.extend([f'%{literal}%'] * 2)
        where=' WHERE '+' AND '.join(clauses) if clauses else ''
        with self.connect() as db:
            rows=db.execute('SELECT * FROM events'+where+' ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?',(*params,limit,offset)).fetchall()
            return [dict(r) for r in rows]

    def detail(self,eid):
        with self.connect() as db:
            row=db.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
            if not row: return None
            result=dict(row)
            result['payload']=json.loads(result['payload'])
            result['history']=[dict(r) for r in db.execute('SELECT status,detail,timestamp FROM history WHERE event_id=? ORDER BY id',(eid,))]
            delivery=db.execute('SELECT payload FROM deliveries WHERE event_id=?',(eid,)).fetchone()
            result['delivery']=json.loads(delivery['payload']) if delivery else None
            return result

    def stats(self):
        with self.connect() as db:
            counts={k:0 for k in ('queued','retrying','success','failed')}
            counts.update({r['status']:r['n'] for r in db.execute('SELECT status,COUNT(*) n FROM events GROUP BY status')})
            total=sum(counts.values())
            latency=db.execute("SELECT AVG(completed_at-created_at)*1000 FROM events WHERE status='success'").fetchone()[0]
            sources=[dict(r) for r in db.execute('SELECT source,COUNT(*) total,SUM(status=\'success\') success,SUM(status=\'failed\') failed FROM events GROUP BY source')]
            return {'total':total,**counts,'success_rate':round(100*counts['success']/total,1) if total else 0,'average_latency_ms':round(latency or 0,1),'sources':sources}

    def analytics(self, window='24h', now=None):
        # UTC buckets, grouped by arrival time; status is the current outcome.
        now = time.time() if now is None else now
        step, count = {'24h':(3600,24),'7d':(86400,7),'30d':(86400,30)}[window]
        end = (int(now)//step+1)*step
        start = end-count*step
        buckets = [{'start':start+i*step,'total':0,'success':0,'failed':0,'pending':0,'average_latency_ms':None} for i in range(count)]
        with self.connect() as db:
            rows = db.execute("""SELECT CAST(created_at / ? AS INTEGER) AS bucket, COUNT(*) AS total,
                SUM(status='success') AS success, SUM(status='failed') AS failed,
                AVG(CASE WHEN status='success' THEN (completed_at-created_at)*1000 END) AS latency
                FROM events WHERE created_at>=? AND created_at<=? GROUP BY bucket""", (step,start,now))
            for r in rows:
                i = int(r['bucket']) - start//step
                if 0 <= i < count:
                    buckets[i].update(total=r['total'],success=r['success'],failed=r['failed'],pending=r['total']-r['success']-r['failed'],average_latency_ms=round(r['latency'],1) if r['latency'] is not None else None)
        return {'window':window,'bucket_seconds':step,'timezone':'UTC','buckets':buckets}
