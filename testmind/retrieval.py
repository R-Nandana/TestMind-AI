"""Local retrieval with optional CodeBERT embeddings; no remote model calls by default."""
import ast, os
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from .analyzer import RULES
def chunks(source,filename="source.py"):
    try: tree=ast.parse(source)
    except SyntaxError:tree=None
    lines=source.splitlines()
    out=[]
    if tree:
        for n in tree.body:
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                out.append({"ref":f"{filename}:{n.lineno}-{n.end_lineno}","text":"\n".join(lines[n.lineno-1:n.end_lineno])[:4000]})
    if not out and source:out=[{"ref":filename+":1","text":source[:4000]}]
    for rule,(level,title,fix) in RULES.items():
        out.append({"ref":f"TestMind rule {rule}","text":f"{title}. Severity {level}. {fix}"})
    return out
def retrieve(source,question,filename="source.py"):
    items=chunks(source,filename)
    docs=[i["text"] for i in items]
    method="TF-IDF cosine similarity"
    if os.getenv("TESTMIND_CODEBERT_MODEL"):
        try:
            from transformers import AutoTokenizer,AutoModel
            import torch
            location=os.environ["TESTMIND_CODEBERT_MODEL"]
            tok=AutoTokenizer.from_pretrained(location,local_files_only=True)
            model=AutoModel.from_pretrained(location,local_files_only=True).eval()
            inp=tok([question]+docs,padding=True,truncation=True,max_length=512,return_tensors="pt")
            with torch.no_grad():
                hidden=model(**inp).last_hidden_state
                mask=inp["attention_mask"].unsqueeze(-1)
                vectors=(hidden*mask).sum(1)/mask.sum(1).clamp(min=1)
                vectors=torch.nn.functional.normalize(vectors,dim=1).cpu().numpy()
            scores=vectors[1:]@vectors[0]
            method="CodeBERT mean-pooled embeddings"
        except Exception:
            scores=None
    else:scores=None
    if scores is None:
        vec=TfidfVectorizer(token_pattern=r"(?u)\b\w+\b",ngram_range=(1,2))
        mat=vec.fit_transform(docs+[question]);scores=(mat[:-1]@mat[-1].T).toarray().ravel()
    idx=np.argsort(-scores)[:4]
    return {"method":method,"matches":[dict(items[i],similarity=round(float(scores[i]),3)) for i in idx if scores[i]>0.03],"note":"Retrieval-only assistant. Results are relevant context, not a generated diagnosis."}
