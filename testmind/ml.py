"""Reproducible proof-of-concept ML. The bundled dataset is synthetic, not a benchmark."""
import csv, os
from functools import lru_cache
from pathlib import Path
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, average_precision_score, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit, GroupKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.dummy import DummyClassifier
from sklearn.inspection import permutation_importance
from .analyzer import FEATURES, scan

# Each group is held together during splitting. All examples are written for this demo.
TEMPLATES=[
("def {name}(x, data=[]):\n    data.append(x)\n    return data", "def {name}(x, data=None):\n    data = [] if data is None else data\n    data.append(x)\n    return data"),
("def {name}(x):\n    try:\n        return int(x)\n    except:\n        return 0", "def {name}(x):\n    try:\n        return int(x)\n    except (ValueError, TypeError):\n        return 0"),
("def {name}(x):\n    return eval(x)", "def {name}(x):\n    return int(x)"),
("def {name}(x):\n    return x / 0", "def {name}(x):\n    return x / 2"),
("def {name}(x):\n    return x is 42", "def {name}(x):\n    return x == 42"),
("def {name}(x):\n    return x\n    print(x)", "def {name}(x):\n    print(x)\n    return x"),
("def {name}(x):\n    return 100 / x", "def {name}(x):\n    if x == 0:\n        return None\n    return 100 / x"),
("def {name}(x):\n    api_key = 'example-not-real'\n    return x", "def {name}(x):\n    return x"),
("def {name}(x):\n    try:\n        return float(x)\n    except Exception:\n        return None", "def {name}(x):\n    try:\n        return float(x)\n    except (ValueError, TypeError):\n        return None"),
("def {name}(x):\n    return x[4]", "def {name}(x):\n    return x[4] if len(x) > 4 else None"),
("import pickle\ndef {name}(x):\n    return pickle.loads(x)", "import json\ndef {name}(x):\n    return json.loads(x)"),
("def {name}(x):\n    return x + 1\n", "def {name}(x):\n    return x - 1\n"), # intended operation is subtraction, semantic defect missed by rules
]
DOMAINS=["inventory","finance","education","health","weather","shipping","retail","research","media","booking"]
def demo_rows():
    for i,d in enumerate(DOMAINS):
        for j,(bug,fix) in enumerate(TEMPLATES):
            for label,template in [(1,bug),(0,fix)]:
                code=template.format(name=f"{d}_{j}")+"\n"
                if i%3==1:code+="\ndef helper(value):\n    return str(value)\n"
                if i%3==2:code+="\ndef helper(value):\n    if value:\n        return True\n    return False\n"
                yield dict(group=d,label=label,source=code,**scan(code)["features"])
def rows():
    path=os.getenv("TESTMIND_DATASET")
    if not path:return list(demo_rows()),"Synthetic paired examples (demonstration only)"
    with open(path,newline="",encoding="utf-8") as fh:
        raw=list(csv.DictReader(fh))
    result=[]
    for row in raw:
        label=int(row["label"])
        if label not in (0,1):raise ValueError("Dataset labels must be 0/1.")
        feat={f:float(row[f]) for f in FEATURES}
        if not all(np.isfinite(value) for value in feat.values()):raise ValueError("Dataset features must be finite.")
        result.append(dict(group=row["group"],label=label,**feat))
    return result,"User-provided feature dataset; provenance and labels must be verified by user"
def metrics(y,p,probs):
    return {"accuracy":round(accuracy_score(y,p),4),"precision":round(precision_score(y,p,zero_division=0),4),"recall":round(recall_score(y,p,zero_division=0),4),"f1":round(f1_score(y,p,zero_division=0),4),"roc_auc":round(roc_auc_score(y,probs),4),"pr_auc":round(average_precision_score(y,probs),4),"confusion_matrix":confusion_matrix(y,p,labels=[0,1]).tolist()}
@lru_cache(maxsize=1)
def train():
    data,desc=rows()
    X=np.array([[r[f] for f in FEATURES] for r in data],dtype=float)
    y=np.array([r["label"] for r in data])
    groups=np.array([r["group"] for r in data])
    if len(set(groups))<5 or set(y)!={0,1}:raise ValueError("Need both classes and at least five groups.")
    tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=42).split(X,y,groups))
    if len(set(y[tr]))<2 or len(set(y[te]))<2:raise ValueError("Both split partitions must contain both labels.")
    models={"Dummy baseline":DummyClassifier(strategy="prior"),"Logistic Regression":make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,random_state=42)),"Random Forest":RandomForestClassifier(n_estimators=120,min_samples_leaf=2,random_state=42,n_jobs=1)}
    try:
        from xgboost import XGBClassifier
        models["XGBoost"]=XGBClassifier(n_estimators=80,max_depth=3,random_state=42,n_jobs=1,eval_metric="logloss")
    except ImportError: pass
    scores={}
    for name,m in models.items():
        m.fit(X[tr],y[tr])
        scores[name]=metrics(y[te],m.predict(X[te]),m.predict_proba(X[te])[:,1])
        cv=GroupKFold(n_splits=min(4,len(set(groups[tr]))))
        scores[name]["group_cv_f1"]=round(float(cross_val_score(m,X[tr],y[tr],groups=groups[tr],cv=cv,scoring="f1",error_score="raise").mean()),4)
    model=models["Random Forest"]
    importance=permutation_importance(model,X[te],y[te],scoring="f1",n_repeats=5,random_state=42).importances_mean
    report={"dataset":desc,"samples":len(y),"training_rows":len(tr),"test_rows":len(te),"training_groups":sorted(set(groups[tr])),"test_groups":sorted(set(groups[te])),"models":scores,"active_model":"Random Forest","importance":[{"feature":f,"value":round(float(v),4)} for f,v in sorted(zip(FEATURES,importance),key=lambda x:-abs(x[1]))],"limitations":"Synthetic examples reuse defect templates across domains; metrics only demonstrate the workflow and are not real-world benchmark evidence. Scores are uncalibrated, not probabilities of actual bugs.","xgboost_available":"XGBoost" in models}
    return model,np.median(X[tr],axis=0),report
def predict(features):
    model,reference,report=train()
    x=np.array([[features[f] for f in FEATURES]],dtype=float)
    risk=float(model.predict_proba(x)[0,1])
    contributions=[]
    method="One-feature replacement sensitivity (not SHAP; non-additive)"
    if os.getenv("TESTMIND_SHAP")=="1":
        try:
            import shap
            arr=np.asarray(shap.TreeExplainer(model).shap_values(x))
            if arr.ndim==3:
                vals=arr[0,:,1] if arr.shape[-1]==2 else arr[1,0,:]
            else: raise ValueError("Unexpected SHAP shape")
            contributions=[{"feature":f,"value":float(x[0,i]),"impact":round(float(vals[i]),4)} for i,f in enumerate(FEATURES)]
            method="TreeSHAP (class 1)"
        except Exception: pass
    if not contributions:
        for i,f in enumerate(FEATURES):
            changed=x.copy();changed[0,i]=reference[i]
            effect=risk-float(model.predict_proba(changed)[0,1])
            contributions.append({"feature":f,"value":float(x[0,i]),"impact":round(effect,4)})
    return {"score":round(risk*100,1),"model":"Random Forest","band":"Elevated" if risk>=.65 else "Moderate" if risk>=.35 else "Low","explanation_method":method,"contributions":sorted(contributions,key=lambda c:-abs(c["impact"]))[:8],"note":"Experimental model score, not calibrated defect probability."}
