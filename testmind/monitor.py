"""Local-first incremental Python quality monitor; no target code is executed."""
from __future__ import annotations
import ast, difflib, hashlib, io, json, os, re, tempfile, tokenize
from pathlib import Path
from .analyzer import scan

MAX_BYTES = 120_000
MAX_FILES = 500
IGNORE = {'.git','.venv','venv','env','node_modules','__pycache__','build','dist','.pytest_cache','.mypy_cache','.idea'}
SEVERITY = {'critical':0,'high':1,'medium':2,'low':3}
PREFIX = re.compile(r'^\s*(?:(?:async\s+)?(?:def|for|with)\s+|(?:if|elif|while|class|except|match|case)\b|(?:else|try|finally)\b)')
def fingerprint(s): return hashlib.sha256(s.encode('utf-8')).hexdigest()

def suggest_fix(source):
    """Offer only a missing-colon repair for a single-line compound statement."""
    try:
        compile(source, '<source>', 'exec')
        return None
    except SyntaxError as e:
        if e.msg != "expected ':'" or not e.lineno:
            return None
        lineno=e.lineno
    lines=source.splitlines(keepends=True)
    if not 1<=lineno<=len(lines): return None
    line=lines[lineno-1]
    # Do not modify commented, multiline or ambiguous headers.
    body=line.rstrip('\r\n')
    if '#' in body or '\\' in body or not PREFIX.match(body) or body.rstrip().endswith(':'):
        return None
    end=len(body.rstrip())
    candidate=body[:end]+':'+line[end:]
    lines[lineno-1]=candidate
    fixed=''.join(lines)
    try: compile(fixed,'<source>','exec')
    except (SyntaxError,ValueError,RecursionError): return None
    return {'line':lineno,'column':end,'replacement':':','source_hash':fingerprint(source),
            'fixed':fixed,'description':'Insert missing colon; recompile to verify syntax (not behavior).',
            'diff':''.join(difflib.unified_diff(source.splitlines(True),fixed.splitlines(True),fromfile='before',tofile='after'))}

def inspect_source(source, filename='source.py', use_ml=False):
    data=scan(source,filename)
    # ast.parse alone permits e.g. return outside function; compile checks scope.
    if data['syntax_ok']:
        try: compile(source,filename,'exec')
        except SyntaxError as e:
            data['syntax_ok']=False
            data['findings'].insert(0,{'rule':'SYNTAX','severity':'critical','title':'Python syntax error',
                'line':e.lineno or 1,'file':filename,'evidence':e.msg,'recommendation':'Correct invalid statement placement.'})
    fix=suggest_fix(source) if not data['syntax_ok'] else None
    data['fix']=fix
    data['prediction']=None
    if use_ml and data['syntax_ok']:
        from .ml import predict
        data['prediction']=predict(data['features'])
    return data

def read_python(path):
    with path.open('rb') as fh:
        raw=fh.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError('File exceeds 120 KB limit.')
    encoding,_=tokenize.detect_encoding(io.BytesIO(raw).readline)
    return raw.decode(encoding),encoding

def replace_verified(root, relative, expected_hash):
    """Fix only the selected, unchanged project file; preserve the original encoding."""
    root=Path(root).resolve()
    candidate=root/relative
    path=candidate.resolve()
    if not path.is_relative_to(root) or path.suffix!='.py' or path!=candidate.absolute() or not path.is_file():
        raise ValueError('Unsafe or unavailable source path.')
    source,encoding=read_python(path)
    if fingerprint(source)!=expected_hash: raise ValueError('File changed since scan. Rescan and review again.')
    fix=suggest_fix(source)
    if not fix: raise ValueError('No verified repair available.')
    # Atomic replace; don't touch backups or project files without the explicit caller action.
    import stat
    fd,name=tempfile.mkstemp(prefix='.testmind-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(fix['fixed'].encode(encoding))
        os.chmod(name,stat.S_IMODE(path.stat().st_mode))
        if fingerprint(read_python(path)[0])!=expected_hash: raise ValueError('File changed during repair.')
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)
    return fix

class ProjectMonitor:
    def __init__(self,root,use_ml=False):
        self.root=Path(root).resolve()
        if not self.root.is_dir(): raise ValueError('Select an existing project directory.')
        self.use_ml=use_ml
        self.cache={}
        self.events=[]
        self.errors={}
        self.truncated=False

    def sweep(self):
        seen=set(); self.errors={}; self.truncated=False
        count=0
        for directory,dirs,files in os.walk(self.root,followlinks=False):
            dirs[:]=sorted(d for d in dirs if d not in IGNORE and not d.startswith('.') and not (Path(directory)/d).is_symlink())
            for file in sorted(files):
                path=Path(directory)/file
                if path.suffix!='.py' or path.is_symlink(): continue
                if count>=MAX_FILES:
                    self.truncated=True
                    break
                count+=1
                relative=path.relative_to(self.root).as_posix();seen.add(relative)
                try:
                    stamp=path.stat()
                    signature=(stamp.st_mtime_ns,stamp.st_ctime_ns,stamp.st_size)
                    prior=self.cache.get(relative)
                    if prior and prior[0]==signature: continue
                    source,_=read_python(path)
                    result=inspect_source(source,relative,self.use_ml)
                    result['source_hash']=fingerprint(source)
                    # Findings diff uses rule + evidence instead of unstable line number.
                    from collections import Counter
                    key=lambda f:(f['rule'],f['evidence'])
                    before=Counter(key(f) for f in prior[1]['findings']) if prior else Counter()
                    after=Counter(key(f) for f in result['findings'])
                    self.events.append({'file':relative,'new':sum((after-before).values()),'resolved':sum((before-after).values())})
                    self.cache[relative]=(signature,result)
                except (OSError,UnicodeError,ValueError,SyntaxError,RecursionError) as e:
                    self.errors[relative]=str(e)
                    self.cache.pop(relative,None)
            if self.truncated: break
        for relative in list(self.cache):
            if relative not in seen:
                prior=self.cache.pop(relative)[1]
                self.events.append({'file':relative,'new':0,'resolved':len(prior['findings']),'removed':True})
        self.events=self.events[-200:]
        reports=[v[1] for v in self.cache.values()]
        risk={r['file']:(r['prediction'] or {}).get('score',0) for r in reports}
        findings=sorted((f for r in reports for f in r['findings']),key=lambda f:(SEVERITY.get(f['severity'],4),-risk.get(f['file'],0),f['file'],f['line']))
        return {'files':len(reports),'findings':findings,'reports':reports,'events':self.events[:],
                'errors':self.errors.copy(),'truncated':self.truncated}

TRACE_HEADER = 'Traceback (most recent call last):'
TRACE_FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+)(?:, in .*)?$')
TRACE_EXCEPTION = re.compile(r'^([A-Za-z_][\w.]*(?:Error|Exception|Warning|Interrupt|Exit|Group))(?::\s*(.*))?$')
class TracebackMonitor:
    """Watch an explicitly chosen local stderr/log file for newly appended tracebacks."""
    def __init__(self,path):
        self.path=Path(path)
        self.identity=None;self.offset=0;self.buffer='';self.frame=None;self.in_trace=False
        self.events=[]
    def sweep(self):
        with self.path.open('rb') as f:
            st=os.fstat(f.fileno());identity=(st.st_dev,st.st_ino)
            if self.identity!=identity or st.st_size<self.offset:
                self.identity=identity;self.offset=max(0,st.st_size-256_000);self.buffer='';self.frame=None;self.in_trace=False
            f.seek(self.offset)
            chunk=f.read(256_000);self.offset=f.tell()
        self.buffer+=chunk.decode('utf-8',errors='replace')
        lines=self.buffer.split('\n');self.buffer=lines.pop()[-8192:]
        for line in lines:
            line=line.rstrip('\r')
            if TRACE_HEADER in line:self.in_trace=True;self.frame=None;continue
            if not self.in_trace:continue
            m=TRACE_FRAME.match(line)
            if m:self.frame=(m.group(1),int(m.group(2)));continue
            m=TRACE_EXCEPTION.match(line)
            if m and self.frame:
                self.events.append({'file':self.frame[0],'line':self.frame[1],'exception':m.group(1),'message':(m.group(2) or '')[:500]})
                self.in_trace=False;self.frame=None
        self.events=self.events[-100:]
        return self.events[:]
