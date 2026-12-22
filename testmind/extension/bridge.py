"""Read a single JSON message from stdin and return diagnostics. Never executes user source."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from testmind.monitor import inspect_source
def main():
    try:
        data=json.loads(sys.stdin.read(800_000))
        print(json.dumps(inspect_source(data['source'],data.get('filename','source.py')),ensure_ascii=True))
    except (KeyError,ValueError,RecursionError) as e:
        print(json.dumps({'error':str(e)}))
if __name__=='__main__':main()
