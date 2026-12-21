import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from testmind.ml import train
result=train()[2]
path=Path("data/model_evaluation.json")
path.parent.mkdir(exist_ok=True)
path.write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
