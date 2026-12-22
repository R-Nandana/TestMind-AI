"""Run with python -m testmind.desktop.main. Python/Tk is the only requirement."""
import json, queue, threading, tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from ..monitor import ProjectMonitor, replace_verified, TracebackMonitor

BG='#101826'; CARD='#172437'; TEXT='#e9f3ff'; MUTED='#a5b6cc'; BLUE='#579afa'; GREEN='#49d9af'
class App:
    def __init__(self, root):
        self.root=root; self.root.title('TestMind AI — Local Code Monitor'); self.root.geometry('1100x720');self.root.minsize(780,540)
        root.configure(bg=BG);self.monitor=None;self.token=0;self.pending=False;self.active=True;self.latest=None;self.rows={};self.results=queue.Queue();self.log_monitor=None;self.log_events=[]
        style=ttk.Style(root); style.theme_use('clam')
        style.configure('.',background=BG,foreground=TEXT,fieldbackground=CARD,font=('Segoe UI',10))
        style.configure('TButton',background=CARD,foreground=TEXT,padding=8);style.map('TButton',background=[('active','#31577c')])
        style.configure('Treeview',background=CARD,fieldbackground=CARD,foreground=TEXT,rowheight=29)
        style.configure('Treeview.Heading',background='#233951',foreground=TEXT,padding=6)
        style.map('Treeview',background=[('selected','#28588d')])
        title=tk.Frame(root,bg=BG);title.pack(fill='x',padx=22,pady=(18,8))
        tk.Label(title,text='TestMind AI',bg=BG,fg=TEXT,font=('Segoe UI',23,'bold')).pack(anchor='w')
        tk.Label(title,text='Live local monitoring • Python • No source uploads',bg=BG,fg=MUTED,font=('Segoe UI',11)).pack(anchor='w')
        bar=ttk.Frame(root);bar.pack(fill='x',padx=22,pady=8)
        ttk.Button(bar,text='Open project folder',command=self.open).pack(side='left')
        self.pause=ttk.Button(bar,text='Pause',command=self.toggle,state='disabled');self.pause.pack(side='left',padx=8)
        ttk.Button(bar,text='Scan now',command=self.refresh).pack(side='left')
        ttk.Button(bar,text='Attach runtime log',command=self.attach_log).pack(side='left',padx=8)
        ttk.Button(bar,text='Export report',command=self.export).pack(side='right')
        self.project=tk.StringVar(value='Choose a Python project to begin.');ttk.Label(root,textvariable=self.project,wraplength=1050).pack(anchor='w',padx=22)
        self.status=tk.StringVar(value='Idle — no project selected');tk.Label(root,textvariable=self.status,bg=BG,fg=GREEN,font=('Segoe UI',11,'bold')).pack(anchor='w',padx=22,pady=8)
        pane=ttk.Panedwindow(root,orient='vertical');pane.pack(fill='both',expand=True,padx=22,pady=(4,10))
        top=ttk.Frame(pane);pane.add(top,weight=3)
        self.tree=ttk.Treeview(top,columns=('severity','file','line','issue'),show='headings',selectmode='browse')
        for c,w in [('severity',95),('file',255),('line',60),('issue',480)]:self.tree.heading(c,text=c.title());self.tree.column(c,width=w,stretch=c in ('file','issue'))
        sc=ttk.Scrollbar(top,orient='vertical',command=self.tree.yview);self.tree.configure(yscrollcommand=sc.set);sc.pack(side='right',fill='y');self.tree.pack(fill='both',expand=True)
        for s,color in [('critical','#ff8496'),('high','#ffbe80'),('medium','#e6d48b'),('low','#9abff8')]:self.tree.tag_configure(s,foreground=color)
        self.tree.bind('<<TreeviewSelect>>',self.select)
        bottom=ttk.Frame(pane);pane.add(bottom,weight=2)
        self.detail=tk.Text(bottom,wrap='word',height=9,bg=CARD,fg=TEXT,insertbackground=TEXT,relief='flat',padx=12,pady=10,font=('Consolas',11));self.detail.pack(fill='both',expand=True)
        self.detail.configure(state='disabled')
        actions=ttk.Frame(bottom);actions.pack(fill='x',pady=8)
        self.fix=ttk.Button(actions,text='Review & apply verified fix',command=self.apply,state='disabled');self.fix.pack(side='left')
        ttk.Button(actions,text='View recent changes',command=self.changes).pack(side='left',padx=8)
        ttk.Button(actions,text='Runtime errors',command=self.runtime_errors).pack(side='left')
        self.ml=tk.BooleanVar(value=False)
        ttk.Checkbutton(actions,text='Optional ML ranking (requires scikit-learn)',variable=self.ml,command=self.ml_toggle).pack(side='right')
        root.after(150,self.drain);root.after(1500,self.tick)
    def show(self,message):
        self.detail.configure(state='normal');self.detail.delete('1.0','end');self.detail.insert('1.0',message);self.detail.configure(state='disabled')
    def open(self):
        folder=filedialog.askdirectory()
        if not folder:return
        self.token+=1;self.pending=False;self.latest=None;self.monitor=ProjectMonitor(folder,self.ml.get());self.active=True;self.pause.configure(text='Pause',state='normal')
        self.project.set(folder);self.tree.delete(*self.tree.get_children());self.rows={};self.fix.configure(state='disabled');self.show('Scanning…');self.refresh()
    def ml_toggle(self):
        if self.ml.get():
            try: import sklearn
            except ImportError:
                self.ml.set(False);messagebox.showinfo('Optional model','Install requirements-ml.txt, then try again.');return
        if self.monitor:
            self.token+=1;self.pending=False;self.latest=None;self.monitor=ProjectMonitor(self.monitor.root,self.ml.get());self.refresh()
    def toggle(self):
        self.active=not self.active;self.pause.configure(text='Pause' if self.active else 'Resume')
        if self.active:self.refresh()
        else:self.status.set('Paused — manual scans still available')
    def attach_log(self):
        filename=filedialog.askopenfilename(title='Select a Python stderr or runtime log')
        if filename:
            self.log_monitor=TracebackMonitor(filename);self.log_events=[];self.runtime_errors()
    def runtime_errors(self):
        if not self.log_monitor:
            self.show('Attach a local runtime log first. Run your program normally and redirect stderr to a file, for example: python app.py 2> errors.log. TestMind reads this file but never runs your program.');return
        self.show('Observed Python tracebacks (not static predictions)\n'+str(self.log_monitor.path)+'\n\n'+'\n\n'.join(f"{e['exception']}: {e['message']}\n{e['file']}:{e['line']}" for e in reversed(self.log_events)) if self.log_events else 'Log attached; no complete traceback detected yet. Select Runtime errors to refresh this view.')
    def tick(self):
        if self.active:
            self.refresh()
            if self.log_monitor:
                try:
                    previous=len(self.log_events);self.log_events=self.log_monitor.sweep()
                    if len(self.log_events)>previous:self.runtime_errors()
                except OSError as e:self.status.set('Runtime log unavailable: '+str(e))
        self.root.after(1500,self.tick)
    def refresh(self):
        if not self.monitor or self.pending:return
        self.pending=True;monitor=self.monitor;token=self.token
        def work():
            try:self.results.put((token,monitor.sweep(),None))
            except Exception as e:self.results.put((token,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def drain(self):
        try:
            while True:
                token,result,error=self.results.get_nowait()
                if token!=self.token:continue
                self.pending=False
                if error:self.status.set('Scan failed: '+error)
                else:self.render(result)
        except queue.Empty:pass
        self.root.after(150,self.drain)
    def render(self,data):
        previous=self.latest;self.latest=data
        if previous and previous['findings']==data['findings'] and previous['reports']==data['reports']:
            self.update_status(data);return
        s=self.tree.selection();old=self.rows.get(s[0]) if s else None
        self.tree.delete(*self.tree.get_children());self.rows={};selected=None
        for i,f in enumerate(data['findings']):
            key=str(i);self.rows[key]=f;self.tree.insert('','end',iid=key,values=(f['severity'].upper(),f['file'],f['line'],f['title']),tags=(f['severity'],))
            if f==old:selected=key
        if selected is not None:self.tree.selection_set(selected)
        else:self.fix.configure(state='disabled')
        self.update_status(data)
        if old and selected is None:self.show('Finding changed or resolved. Select another finding.')
    def update_status(self,data):
        errors=len(data['errors']);limited=' • file limit reached' if data['truncated'] else ''
        self.status.set(('Watching' if self.active else 'Paused')+f" • {data['files']} files • {len(data['findings'])} findings • {errors} unreadable • {len(self.log_events)} runtime errors"+limited)
    def report_for(self,f):
        return next((r for r in self.latest['reports'] if r['file']==f['file']),None) if self.latest else None
    def select(self,event=None):
        sel=self.tree.selection()
        if not sel:return
        f=self.rows[sel[0]];r=self.report_for(f);fix=r.get('fix') if r else None
        prediction=r.get('prediction') if r else None
        detail=f"{f['file']}:{f['line']} • {f['rule']}\n{f['title']}\n\nEvidence: {f['evidence']}\nRecommendation: {f['recommendation']}"
        if prediction:detail+=f"\nExperimental ML score: {prediction['score']}% ({prediction['band']}; synthetic training)"
        if fix:detail+='\n\nVerified syntax repair preview:\n'+fix['diff']
        self.show(detail);self.fix.configure(state='normal' if fix else 'disabled')
    def apply(self):
        sel=self.tree.selection()
        if not sel:return
        f=self.rows[sel[0]];r=self.report_for(f);fix=r.get('fix') if r else None
        if not fix:return
        if not messagebox.askyesno('Apply repair?',f"Modify {f['file']}?\n\n{fix['diff']}\nSyntax will be rechecked. This does not verify behavior."):return
        try:
            replace_verified(self.monitor.root,f['file'],fix['source_hash']);self.show('Repair applied. Rescanning…');self.fix.configure(state='disabled');self.refresh()
        except (ValueError,OSError) as e:messagebox.showerror('Repair not applied',str(e));self.refresh()
    def changes(self):
        if not self.latest:return
        lines=[f"{e['file']}: +{e['new']} new / -{e['resolved']} resolved"+(' (removed)' if e.get('removed') else '') for e in reversed(self.latest['events'])]
        lines.extend(f"Scan error: {p}: {msg}" for p,msg in self.latest['errors'].items())
        self.show('Recent scan changes\n\n'+'\n'.join(lines[:60]))
    def export(self):
        if not self.latest:return
        name=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON report','*.json')])
        if name:
            try:
                # Omit original/fixed source and evidence from exported summary.
                report={k:v for k,v in self.latest.items() if k not in ('reports','findings')}
                report['findings']=[{k:v for k,v in f.items() if k!='evidence'} for f in self.latest['findings']]
                Path(name).write_text(json.dumps(report,indent=2),encoding='utf-8')
            except OSError as e:messagebox.showerror('Export failed',str(e))
def main():
    root=tk.Tk();App(root);root.mainloop()
if __name__=='__main__':main()
