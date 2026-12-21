import json, os, sqlite3
from pathlib import Path
from datetime import datetime, timezone
def connect():
    path=Path(os.getenv("TESTMIND_DB",str(Path(__file__).resolve().parent.parent/"data"/"history.sqlite3")))
    path.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS analyses (id INTEGER PRIMARY KEY, created TEXT NOT NULL, filename TEXT NOT NULL, report TEXT NOT NULL)")
    return conn

def save(report):
    # Keep summary, not uploaded source or line evidence (which may contain secrets).
    safe={k:v for k,v in report.items() if k not in ("findings","functions")}
    safe["findings"]=[{k:v for k,v in row.items() if k!="evidence"} for row in report["findings"]]
    with connect() as db:
        cur=db.execute("INSERT INTO analyses (created,filename,report) VALUES(?,?,?)",(datetime.now(timezone.utc).isoformat(),report["file"],json.dumps(safe)))
        return cur.lastrowid

def history():
    with connect() as db:
        rows=db.execute("SELECT id,created,filename,report FROM analyses ORDER BY id DESC LIMIT 50").fetchall()
        return [{"id":i,"created":c,"filename":f,"report":json.loads(r)} for i,c,f,r in rows]

def clear():
    with connect() as db:db.execute("DELETE FROM analyses")
