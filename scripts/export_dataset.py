"""Export authored synthetic examples, or extract features from a labelled JSONL corpus."""
import argparse,csv,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from testmind.ml import demo_rows
from testmind.analyzer import scan,FEATURES
p=argparse.ArgumentParser()
p.add_argument("--output",default="data/synthetic_demo.csv")
p.add_argument("--manifest",help="JSONL records with source, label 0/1, group (project or defect family); optional independent corpus")
args=p.parse_args()
if args.manifest:
    records=[]
    for line in Path(args.manifest).read_text(encoding="utf-8").splitlines():
        if not line.strip():continue
        row=json.loads(line)
        report=scan(row["source"])
        if row["label"] not in (0,1) or not row.get("group") or not report["syntax_ok"]:raise ValueError("Need valid Python, a group, and binary labels.")
        records.append(dict(row,**report["features"]))
else:records=list(demo_rows())
path=Path(args.output);path.parent.mkdir(exist_ok=True,parents=True)
with path.open("w",newline="",encoding="utf-8") as fh:
    w=csv.DictWriter(fh,fieldnames=["group","label","source"]+FEATURES,extrasaction="ignore");w.writeheader();w.writerows(records)
print(f"Wrote {len(records)} rows to {path}")
