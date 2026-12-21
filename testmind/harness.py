"""Executed INSIDE a container, or on trusted local fixtures via explicit CLI."""
import contextlib, dis, io, json, sys, time, types

class Quiet(io.TextIOBase):
    def write(self,s):return len(s)

def line_inventory(co):
    lines={line for _,line in dis.findlinestarts(co) if line>0}
    for c in co.co_consts:
        if isinstance(c,types.CodeType):lines.update(line_inventory(c))
    return lines

def run(payload,quiet=True):
    source=payload["source"];cases=payload["cases"]
    scope={"__name__":"testmind_target","__file__":"source.py"}
    start=time.perf_counter()
    results=[];seen=set()
    def trace(frame,event,arg):
        if event=="line" and frame.f_code.co_filename=="source.py":seen.add(frame.f_lineno)
        return trace
    try:code=compile(source,"source.py","exec")
    except Exception as e:return {"results":[],"error":f"{type(e).__name__}: {e}","coverage":None}
    executable=line_inventory(code)
    try:
        with (contextlib.redirect_stdout(Quiet()) if quiet else contextlib.nullcontext()),(contextlib.redirect_stderr(Quiet()) if quiet else contextlib.nullcontext()):
            sys.settrace(trace)
            exec(code,scope)
            for c in cases:
                t=time.perf_counter()
                row={"name":c["name"],"function":c["function"]}
                if not c.get("expected_set") and not c.get("raises"):
                    row.update(status="skipped",detail="Expected behaviour not confirmed.")
                else:
                    try:
                        got=scope[c["function"]](*c["args"])
                        if c.get("raises"):row.update(status="failed",detail=f"Expected {c['raises']} but returned normally.")
                        else:
                            match=got==c["expected"]
                            row.update(status="passed" if match else "failed",detail=f"Expected {c['expected']!r}; got {got!r}"[:500])
                    except Exception as e:
                        match=type(e).__name__==c.get("raises")
                        row.update(status="passed" if match else "failed",detail=f"{type(e).__name__}: {e}"[:500])
                row["duration_ms"]=round((time.perf_counter()-t)*1000,3);results.append(row)
    except BaseException as e:return {"results":results,"error":f"{type(e).__name__}: {e}"[:500],"coverage":None}
    finally:sys.settrace(None)
    return {"results":results,"error":None,"coverage":{"kind":"Bytecode-mapped executed source lines (approximate)","executed":sorted(seen&executable),"missing":sorted(executable-seen),"percent":round(len(seen&executable)/len(executable)*100,1) if executable else None},"duration_ms":round((time.perf_counter()-start)*1000,3)}

if __name__=="__main__":
    print(json.dumps(run(json.load(sys.stdin)),allow_nan=False))
