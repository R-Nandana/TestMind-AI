from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from .packages import desktop_zip, extension_vsix
from .monitor import inspect_source
from pydantic import BaseModel, Field
from collections import Counter
import base64, io, zipfile, json, os
from .analyzer import scan
from .ml import train,predict
from .retrieval import retrieve
from .testgen import plan,pytest_source
from .runner import isolated,docker_available,trusted_local
from .demo import DEMO,FIXED,DEMO_CASES,DISCOUNT_REQUIREMENT,DISCOUNT_BEFORE,DISCOUNT_AFTER,DISCOUNT_CASES
from . import storage, llm

def hosted():
    return os.getenv("VERCEL") == "1" or os.getenv("TESTMIND_HOSTED") == "1"

app=FastAPI(title="TestMind AI",version="1.0.0",description="Local-first Python software quality research prototype.")
class Source(BaseModel):
    source:str=Field(max_length=120000)
    filename:str=Field(default="source.py",max_length=200)
class Query(Source):
    question:str=Field(min_length=1,max_length=2000)
    consent:bool=False
class Cases(BaseModel):
    name:str=Field(max_length=100)
    function:str=Field(pattern=r"^[A-Za-z_]\w*$",max_length=100)
    args:list[Any]=Field(max_length=20)
    expected:Any=None
    expected_set:bool=False
    raises:str=Field(default="",pattern=r"^([A-Za-z_]\w*)?$",max_length=100)
class Tests(Source):cases:list[Cases]=Field(max_length=80)
class Comparison(Source):
    previous:str=Field(max_length=120000)
class Archive(BaseModel):
    content:str=Field(max_length=3500000)

def analysis(data:Source,record=True):
    try:
        report=scan(data.source,data.filename)
        report["prediction"]=predict(report["features"]) if report["syntax_ok"] else None
        report["counts"]={k:sum(f["severity"]==k for f in report["findings"]) for k in ("critical","high","medium","low")}
        report["pipeline"]=[{"name":"Static analysis","status":"complete"},{"name":"Defect-risk model","status":"complete" if report["syntax_ok"] else "skipped"},{"name":"Test candidate generation","status":"complete" if report["syntax_ok"] else "skipped"}]
        report["test_candidates"]=len(plan(report["functions"]))
        if record and not hosted():report["id"]=storage.save(report)
        return report
    except (ValueError,RecursionError) as e:raise HTTPException(400,str(e))

@app.get("/api/health")
def health():
    cloud=hosted()
    return {"status":"online","runner":"Built-in demo only" if cloud else ("ready" if docker_available() else "Docker unavailable"),"model":"Random Forest","storage":"Browser session" if cloud else "SQLite","mode":"Hosted research demo" if cloud else "Local research prototype","hosted":cloud,"llm_configured":not cloud and llm.configured()}
@app.get("/api/demo")
def demo():return {"source":DEMO,"fixed":FIXED,"cases":DEMO_CASES}
@app.get("/api/demo-run")
def demo_run():
    if hosted():
        # Only these fixed, reviewed demonstration fixtures run on the server.
        from .harness import run as run_fixture
        return {"before":run_fixture({"source":DEMO,"cases":DEMO_CASES},quiet=False),"after":run_fixture({"source":FIXED,"cases":DEMO_CASES},quiet=False),"mode":"Built-in trusted fixtures only; no user code executed."}
    return {"before":trusted_local(DEMO,DEMO_CASES),"after":trusted_local(FIXED,DEMO_CASES),"mode":"Built-in trusted fixtures only; no user code executed."}
@app.get("/api/requirement-demo")
def requirement_demo():
    # Execute only immutable project-owned fixture code. No caller-supplied source.
    from .harness import run as run_fixture
    before = run_fixture({"source":DISCOUNT_BEFORE,"cases":DISCOUNT_CASES},quiet=False)
    after = run_fixture({"source":DISCOUNT_AFTER,"cases":DISCOUNT_CASES},quiet=False)
    def passes(result):
        return not result["error"] and len(result["results"]) == len(DISCOUNT_CASES) and all(x["status"] == "passed" for x in result["results"])
    return {"requirement":DISCOUNT_REQUIREMENT,"source":DISCOUNT_BEFORE,"fixed":DISCOUNT_AFTER,"cases":DISCOUNT_CASES,
            "before":before,"after":after,"gate_before":"passed" if passes(before) else "failed","gate_after":"passed" if passes(after) else "failed",
            "note":"Fixed demonstration requirement; results verify only these four approved tests."}
@app.post("/api/analyze")
def analyze(data:Source):return analysis(data)
@app.post("/api/compare")
def compare(data:Comparison):
    before=analysis(Source(source=data.previous,filename=data.filename),False)
    after=analysis(Source(source=data.source,filename=data.filename),False)
    a,b=Counter(f["rule"] for f in before["findings"]),Counter(f["rule"] for f in after["findings"])
    def changed(counter):return [{"rule":rule,"count":count} for rule,count in sorted(counter.items())]
    return {"before":before,"after":after,"new":changed(b-a),"resolved":changed(a-b),"note":"Finding-count comparison by rule, not proof that a bug was fixed."}
@app.post("/api/generate")
def generate(data:Source):
    try:
        report=scan(data.source,data.filename)
        return {"cases":plan(report["functions"]),"syntax_ok":report["syntax_ok"],"note":"Heuristic candidates. Confirm expected values or exceptions before execution."}
    except ValueError as e:raise HTTPException(400,str(e))
@app.post("/api/export-tests")
def export_tests(data:Tests):return {"code":pytest_source([c.model_dump() for c in data.cases])}
@app.post("/api/run")
def run(data:Tests):
    if hosted():raise HTTPException(503,"Hosted demo does not execute uploaded code. Run the GitHub project locally with Docker, or use the built-in test demo.")
    if len(json.dumps([c.model_dump() for c in data.cases]))>100000:raise HTTPException(400,"Test data exceeds size limit.")
    try:return isolated(data.source,[c.model_dump() for c in data.cases])
    except (RuntimeError,ValueError,TimeoutError) as e:raise HTTPException(503,str(e))
@app.post("/api/retrieve")
def retrieval(data:Query):
    try:
        result=retrieve(data.source,data.question,data.filename)
        if data.consent:
            if hosted():raise HTTPException(503,"External LLM calls are disabled in this public demo; use local retrieval.")
            result["answer"]=llm.generate_answer(data.question,result["matches"])
            result["note"]="Optional LLM-generated answer; review the retrieved sources and verify suggestions."
        return result
    except RuntimeError as e:raise HTTPException(503,str(e))
@app.get("/api/models")
def models():return train()[2]
@app.get("/api/history")
def history():return [] if hosted() else storage.history()
@app.delete("/api/history")
def clear():
    if hosted():raise HTTPException(403,"Hosted analysis history is stored only in your browser.")
    storage.clear();return {"deleted":True}
@app.post("/api/archive")
def archive(data:Archive):
    try:
        raw=base64.b64decode(data.content,validate=True)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries=[i for i in z.infolist() if not i.is_dir() and i.filename.endswith(".py") and not any(p in {".git",".venv","venv","__pycache__","node_modules"} for p in i.filename.split("/"))]
            if len(entries)>30 or sum(i.file_size for i in entries)>500000:raise ValueError("Archive limit: 30 Python files, 500 KB uncompressed total.")
            result=[]
            for i in entries:
                if i.file_size>120000:continue
                with z.open(i) as fh:
                    code=fh.read(120001).decode("utf-8",errors="replace")
                result.append(analysis(Source(source=code,filename=i.filename[-200:]),False))
            if not result:raise ValueError("No supported Python files in the archive.")
            return {"files":result,"total_findings":sum(len(x["findings"]) for x in result)}
    except (ValueError,zipfile.BadZipFile,RuntimeError) as e:raise HTTPException(400,str(e))
@app.get("/download/desktop")
def download_desktop():
    return Response(desktop_zip(),media_type="application/zip",headers={"Content-Disposition":'attachment; filename="TestMind-AI-Desktop.zip"'})

@app.get("/download/vscode")
def download_vscode():
    return Response(extension_vsix(),media_type="application/octet-stream",headers={"Content-Disposition":'attachment; filename="TestMind-AI-2.0.0.vsix"'})

@app.post("/api/live-check")
def live_check(data:Source):
    try:return inspect_source(data.source,data.filename)
    except (ValueError,RecursionError) as e:raise HTTPException(400,str(e))

app.mount("/",StaticFiles(directory=Path(__file__).with_name("web"),html=True),name="web")
