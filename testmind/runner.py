import json, shutil, subprocess, sys, tempfile, uuid
from pathlib import Path

HARNESS=Path(__file__).with_name("harness.py")
IMAGE="python:3.12-slim"

def docker_available():
    if not shutil.which("docker"):return False
    try:return subprocess.run(["docker","image","inspect",IMAGE],capture_output=True,timeout=3).returncode==0
    except Exception:return False

def _invoke(command,payload,timeout=15):
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        proc=subprocess.run(command,input=json.dumps(payload).encode(),stdout=out,stderr=err,timeout=timeout)
        out.seek(0);err.seek(0)
        if proc.returncode:raise RuntimeError(f"Execution worker exited with code {proc.returncode}: {err.read(1000).decode(errors='replace')}")
        raw=out.read(1_000_001)
        if len(raw)>1_000_000:raise RuntimeError("Worker result exceeded output limit.")
        return json.loads(raw)

def isolated(source,cases):
    if not docker_available():raise RuntimeError("Docker runner is unavailable. Start Docker and pull python:3.12-slim. No source code was executed.")
    name="testmind-"+uuid.uuid4().hex
    command=["docker","run","--rm","--pull=never","--name",name,"--network=none","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges","--memory=256m","--memory-swap=256m","--pids-limit=32","--cpus=0.5","--user=65534:65534","--tmpfs=/tmp:rw,noexec,nosuid,size=8m","--log-driver=none","-i",IMAGE,"python","-I","-B","-c",HARNESS.read_text()]
    try:return _invoke(command,{"source":source,"cases":cases},20)
    except subprocess.TimeoutExpired as e:raise RuntimeError("Execution stopped: time limit exceeded.") from e
    finally:
        try:subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=5)
        except Exception:pass

def trusted_local(source,cases):
    """ONLY for explicitly trusted files in local CLI and test suite. Never invoked by API."""
    return _invoke([sys.executable,"-I","-B",str(HARNESS)],{"source":source,"cases":cases})

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description="Execute trusted local source or isolated Docker tests.")
    p.add_argument("source");p.add_argument("cases");p.add_argument("--trusted-local",action="store_true",help="Execute ONLY code you own/trust directly on your machine.")
    a=p.parse_args()
    source=Path(a.source).read_text();cases=json.loads(Path(a.cases).read_text())
    print(json.dumps((trusted_local if a.trusted_local else isolated)(source,cases),indent=2))
