'use strict';
const vscode=require('vscode');
const cp=require('child_process');
const path=require('path');
function activate(context){
 const diagnostics=vscode.languages.createDiagnosticCollection('TestMind AI');
 const output=vscode.window.createOutputChannel('TestMind AI');
 const status=vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right,40);
 status.text='$(shield) TestMind';status.command='testmind.scan';status.show();
 const timers=new Map(), jobs=new Map(), fixes=new Map();
 function clear(doc){const key=doc.uri.toString();clearTimeout(timers.get(key));timers.delete(key);jobs.get(key)?.kill();jobs.delete(key);fixes.delete(key);diagnostics.delete(doc.uri)}
 function schedule(doc,delay=450){
  if(doc.languageId!=='python'||doc.uri.scheme!=='file')return;
  const key=doc.uri.toString();clearTimeout(timers.get(key));jobs.get(key)?.kill();jobs.delete(key);fixes.delete(key);diagnostics.delete(doc.uri);
  if(!vscode.workspace.isTrusted||!vscode.workspace.getConfiguration('testmind').get('enabled'))return;
  timers.set(key,setTimeout(()=>scan(doc),delay));
 }
 function scan(doc){
  const key=doc.uri.toString();timers.delete(key);
  if(doc.isClosed||doc.languageId!=='python'||!vscode.workspace.isTrusted||!vscode.workspace.getConfiguration('testmind').get('enabled'))return;
  const source=doc.getText(),version=doc.version;
  if(source.length>120000){status.text='$(warning) TestMind: file too large';return}
  const cfg=vscode.workspace.getConfiguration('testmind');
  // Only user-level setting can select the executable, not a project-supplied setting.
  const python=cfg.inspect('pythonPath')?.globalValue|| (process.platform==='win32'?'python':'python3');
  const bridge=context.asAbsolutePath('bridge.py');
  let child;
  try{child=cp.spawn(python,['-I',bridge],{cwd:context.extensionPath,windowsHide:true,stdio:['pipe','pipe','pipe']})}catch(e){output.appendLine(String(e));return}
  jobs.set(key,child);status.text='$(sync~spin) TestMind';let out='',err='';
  const timeout=setTimeout(()=>child.kill(),12000);
  child.stdout.on('data',b=>{out+=b.toString();if(out.length>2000000)child.kill()});
  child.stderr.on('data',b=>{if(err.length<5000)err+=b.toString()});
  child.on('error',e=>{clearTimeout(timeout);if(jobs.get(key)===child){jobs.delete(key);status.text='$(warning) TestMind: Python unavailable';output.appendLine(e.message)}});
  child.stdin.on('error',()=>{});
  child.on('close',code=>{
    clearTimeout(timeout);
    if(jobs.get(key)!==child||doc.isClosed||doc.version!==version)return;
    jobs.delete(key);
    try{
      const report=JSON.parse(out);
      if(code!==0||report.error)throw new Error(report.error||err||'Analyzer failed');
      const findings=report.findings.map(f=>{
        const line=Math.max(0,Math.min(doc.lineCount-1,(f.line||1)-1));
        const range=doc.lineAt(line).range;
        const severity=({critical:vscode.DiagnosticSeverity.Error,high:vscode.DiagnosticSeverity.Warning,medium:vscode.DiagnosticSeverity.Warning,low:vscode.DiagnosticSeverity.Information})[f.severity];
        const d=new vscode.Diagnostic(range,f.title+' — '+f.evidence+'\n'+f.recommendation,severity);d.source='TestMind AI';d.code=f.rule;return d;
      });
      diagnostics.set(doc.uri,findings);
      if(report.fix)fixes.set(key,{version,fix:report.fix});else fixes.delete(key);
      status.text='$(shield) TestMind: '+findings.length+' findings';status.tooltip='Local Python analysis; potential findings are not proof of defects.';
    }catch(e){status.text='$(warning) TestMind: scan failed';output.appendLine(String(e).slice(0,500))}
  });
  child.stdin.end(JSON.stringify({source,filename:path.basename(doc.fileName)}),'utf8');
 }
 const provider={provideCodeActions(doc,range,ctx){
   const item=fixes.get(doc.uri.toString());if(!item||item.version!==doc.version||!ctx.diagnostics.some(d=>d.source==='TestMind AI'&&d.code==='SYNTAX'))return [];
   const f=item.fix;const line=f.line-1;const column=Array.from(doc.lineAt(line).text).slice(0,f.column).join('').length;
   const action=new vscode.CodeAction('TestMind: Insert missing colon (syntax verified)',vscode.CodeActionKind.QuickFix);
   action.diagnostics=ctx.diagnostics.filter(d=>d.source==='TestMind AI'&&d.code==='SYNTAX');
   action.command={command:'testmind.applyColon',title:'Review TestMind fix',arguments:[doc.uri.toString(),item.version,line,column,f.diff]};
   return [action];
 }};
 context.subscriptions.push(diagnostics,output,status,
   vscode.commands.registerCommand('testmind.scan',()=>{const d=vscode.window.activeTextEditor?.document;if(d)schedule(d,0)}),
   vscode.commands.registerCommand('testmind.applyColon',async(key,version,line,column,diff)=>{
      const doc=vscode.workspace.textDocuments.find(d=>d.uri.toString()===key);if(!doc||doc.version!==version||!fixes.has(key))return;
      const result=await vscode.window.showInformationMessage('Review syntax-only repair: '+diff,{modal:true},'Apply fix');
      if(result!=='Apply fix'||doc.version!==version)return;
      const edit=new vscode.WorkspaceEdit();edit.insert(doc.uri,new vscode.Position(line,column),':');await vscode.workspace.applyEdit(edit);schedule(doc,0);
   }),
   vscode.languages.registerCodeActionsProvider({language:'python',scheme:'file'},provider,{providedCodeActionKinds:[vscode.CodeActionKind.QuickFix]}),
   vscode.workspace.onDidOpenTextDocument(d=>schedule(d)),
   vscode.workspace.onDidChangeTextDocument(e=>schedule(e.document)),
   vscode.workspace.onDidSaveTextDocument(d=>schedule(d,0)),
   vscode.workspace.onDidCloseTextDocument(clear),
   vscode.workspace.onDidChangeConfiguration(e=>{if(e.affectsConfiguration('testmind'))vscode.workspace.textDocuments.forEach(d=>schedule(d,0))}),
   {dispose(){for(const t of timers.values())clearTimeout(t);for(const job of jobs.values())job.kill()}}
 );
 vscode.workspace.textDocuments.forEach(d=>schedule(d));
}
module.exports={activate,deactivate(){}};
