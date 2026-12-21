"""Static Python analysis. Submitted code is parsed, never imported or executed here."""
import ast
from collections import Counter

RULES = {
    "TM001": ("high", "Mutable default argument", "Use None as the default and initialise a fresh object inside the function."),
    "TM002": ("high", "Bare exception handler", "Catch specific exceptions and handle or re-raise unexpected failures."),
    "TM003": ("critical", "Dynamic code execution", "Avoid eval/exec for untrusted data. Use a structured parser or an explicit dispatch table."),
    "TM004": ("critical", "Literal zero divisor", "Validate the divisor before division/modulo and handle zero explicitly."),
    "TM005": ("medium", "Identity comparison with a literal", "Use == or != for value comparisons. Reserve is for identity, such as None."),
    "TM006": ("medium", "Possibly unreachable statement", "Remove the statement or revise control flow after this unconditional exit."),
    "TM007": ("medium", "Potential unguarded division", "Verify non-zero input with an explicit guard or targeted tests; review surrounding callers."),
    "TM008": ("high", "Potential hardcoded credential", "Move sensitive configuration to environment variables or a secret manager."),
    "TM009": ("medium", "Broad exception handler", "Catch a narrower exception type where practical and avoid swallowing failures."),
    "TM010": ("low", "Complex function", "Consider decomposing branching logic into smaller functions and add branch-focused tests."),
    "TM011": ("medium", "Possible out-of-range indexing", "Check sequence length before indexing or add tests for empty and short inputs."),
    "TM012": ("medium", "Possible unsafe deserialization", "Do not deserialize untrusted pickle data. Choose JSON or another safe format."),
}
FEATURES = ["lines", "functions", "classes", "conditionals", "loops", "calls", "exceptions", "max_nesting", "complexity", "returns", "arguments", "divisions", "subscripts", "mutable_defaults", "bare_handlers", "dynamic_exec", "zero_divisors", "literal_identity", "unreachable", "unguarded_divisions", "hardcoded_credentials", "broad_handlers", "complex_functions", "index_risk", "unsafe_pickle"]
FEATURE_RULES = dict(zip(FEATURES[13:], ["TM001","TM002","TM003","TM004","TM005","TM006","TM007","TM008","TM009","TM010","TM011","TM012"]))

def _depth(node, current=0):
    return max([current] + [_depth(c, current + int(isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.Match)))) for c in ast.iter_child_nodes(node)])

def _complexity(node):
    return 1 + sum(1 for x in ast.walk(node) if isinstance(x, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension))) + sum(len(x.values)-1 for x in ast.walk(node) if isinstance(x, ast.BoolOp))

def scan(source: str, filename="source.py"):
    if len(source) > 120_000: raise ValueError("Source exceeds the 120,000 character limit.")
    f = dict.fromkeys(FEATURES, 0)
    f["lines"] = sum(bool(line.strip()) and not line.lstrip().startswith("#") for line in source.splitlines())
    findings, functions = [], []
    lines = source.splitlines()
    def add(rule, node, evidence=None):
        level, title, fix = RULES[rule]
        line = getattr(node, "lineno", 1)
        findings.append(dict(rule=rule, severity=level,title=title,line=line,file=filename,evidence=evidence if evidence is not None else (lines[line-1].strip()[:300] if line<=len(lines) else ""),recommendation=fix))
    try:
        tree=ast.parse(source, filename=filename)
        nodes=list(ast.walk(tree))
        if len(nodes)>25000: raise ValueError("Source is too complex for this analysis limit.")
        f["max_nesting"]=_depth(tree)
    except SyntaxError as e:
        return {"file":filename,"syntax_ok":False,"features":f,"functions":[],"findings":[dict(rule="SYNTAX",severity="critical",title="Python syntax error",line=e.lineno or 1,file=filename,evidence=e.msg,recommendation="Fix syntax before analysing or running tests.")]}
    except RecursionError as e: raise ValueError("Source nesting is too deep.") from e
    for n in nodes:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            f["functions"]+=1
            complexity=_complexity(n)
            args=n.args.posonlyargs+n.args.args
            f["arguments"]+=len(args)+len(n.args.kwonlyargs)
            if isinstance(n,ast.FunctionDef) and n in tree.body and not n.decorator_list and not n.args.kwonlyargs and not n.args.vararg and not n.args.kwarg:
                functions.append({"name":n.name,"line":n.lineno,"args":[{"name":a.arg,"annotation":ast.unparse(a.annotation) if a.annotation else ""} for a in args],"required":len(args)-len(n.args.defaults),"complexity":complexity})
            if any(isinstance(x,(ast.List,ast.Dict,ast.Set)) for x in n.args.defaults+n.args.kw_defaults): add("TM001",n)
            if complexity>=8: add("TM010",n)
        if isinstance(n,ast.ClassDef):f["classes"]+=1
        if isinstance(n,(ast.If,ast.IfExp,ast.Match)):f["conditionals"]+=1
        if isinstance(n,(ast.For,ast.AsyncFor,ast.While)):f["loops"]+=1
        if isinstance(n,ast.Return):f["returns"]+=1
        if isinstance(n,ast.ExceptHandler):
            f["exceptions"]+=1
            if n.type is None:add("TM002",n)
            elif isinstance(n.type,ast.Name) and n.type.id in ("Exception","BaseException"):add("TM009",n)
        if isinstance(n,ast.Call):
            f["calls"]+=1
            if isinstance(n.func,ast.Name) and n.func.id in ("eval","exec"):add("TM003",n)
            if isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id in ("pickle","dill") and n.func.attr in ("load","loads"):add("TM012",n)
        if isinstance(n,ast.BinOp) and isinstance(n.op,(ast.Div,ast.FloorDiv,ast.Mod)):
            f["divisions"]+=1
            if isinstance(n.right,ast.Constant) and type(n.right.value) in (int,float) and n.right.value==0:add("TM004",n)
            elif not isinstance(n.right,ast.Constant):add("TM007",n)
        if isinstance(n,ast.Compare):
            if any(isinstance(op,(ast.Is,ast.IsNot)) and isinstance(v,ast.Constant) and type(v.value) in (str,int,float,bytes) for op,v in zip(n.ops,n.comparators)):add("TM005",n)
        if isinstance(n,ast.Subscript):
            f["subscripts"]+=1
            if isinstance(n.slice,ast.Constant) and type(n.slice.value)==int:add("TM011",n)
        if isinstance(n, (ast.Assign,ast.AnnAssign)) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str) and n.value.value:
            targets=n.targets if isinstance(n,ast.Assign) else [n.target]
            if any(isinstance(t,ast.Name) and any(k in t.id.lower() for k in ("password","secret","api_key","access_token")) for t in targets):add("TM008",n,"Potential credential assignment (value redacted).")
        for field in ("body","orelse","finalbody"):
            body=getattr(n,field,None)
            if isinstance(body,list):
                for i,item in enumerate(body[:-1]):
                    if isinstance(item,(ast.Return,ast.Raise,ast.Break,ast.Continue)):
                        add("TM006",body[i+1]);break
    f["complexity"]=_complexity(tree)
    counts=Counter(x["rule"] for x in findings)
    for feature,rule in FEATURE_RULES.items(): f[feature]=counts[rule]
    return {"file":filename,"syntax_ok":True,"features":f,"functions":functions,"findings":sorted(findings,key=lambda x:(x["line"],x["rule"]))}
