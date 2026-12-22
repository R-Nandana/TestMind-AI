"use strict";
const $=id=>document.getElementById(id);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let last=null,filename="source.py",demo=null,toastTimer,hosted=false,requirementDemo=null;
let browserHistory=[];
function remember(r){
 if(!hosted)return;
 const summary={...r};delete summary.functions;
 summary.findings=(r.findings||[]).map(({evidence,...f})=>f);
 const item={id:Date.now(),created:new Date().toISOString(),filename:r.file||filename,report:summary};
 browserHistory=[item,...browserHistory].slice(0,30);
 try{sessionStorage.setItem("tm-history",JSON.stringify(browserHistory))}catch{}
}
function restoreHistory(){try{const h=JSON.parse(sessionStorage.getItem("tm-history")||"[]");if(Array.isArray(h))browserHistory=h}catch{}}

function toast(message,error=false){const t=$("feedback");t.textContent=message;t.classList.toggle("error",error);t.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.hidden=true,6500)}
async function api(path,body,method){const res=await fetch("/api/"+path,{method:method||(body===undefined?"GET":"POST"),headers:{"Content-Type":"application/json"},...(body!==undefined?{body:JSON.stringify(body)}:{})});const data=await res.json();if(!res.ok)throw Error(typeof data.detail==="string"?data.detail:JSON.stringify(data.detail||data));return data}
async function action(el,fn){const old=el.textContent;el.disabled=true;el.textContent="Working…";try{await fn()}catch(e){toast(e.message,true)}finally{el.disabled=false;el.textContent=old}}
function state(){return {source:$("source").value,filename}}
function setSource(code,name="source.py"){filename=name;$("filename").textContent=name;$("source").value=code;updateLines()}
function updateLines(){const n=$("source").value.split("\n").length;$("numbers").textContent=Array.from({length:n},(_,i)=>i+1).join("\n");$("line-count").textContent=n+" lines"}
$("source").addEventListener("input",updateLines);$("source").addEventListener("scroll",()=>{$("numbers").scrollTop=$("source").scrollTop});
$("source").addEventListener("keydown",e=>{if(e.key==="Tab"){e.preventDefault();const t=e.currentTarget;const a=t.selectionStart,b=t.selectionEnd;t.setRangeText("    ",a,b,"end");updateLines()}});
function setTheme(theme){document.documentElement.dataset.theme=theme;$("theme").textContent="Switch to "+(theme==="dark"?"light":"dark")+" mode";try{localStorage.setItem("tm-theme",theme)}catch{}}
try{setTheme(localStorage.getItem("tm-theme")==="dark"?"dark":"light")}catch{setTheme("light")}
$("theme").onclick=()=>setTheme(document.documentElement.dataset.theme==="dark"?"light":"dark");
$("mobile-menu").onclick=()=>document.querySelector(".sidebar").classList.toggle("open");
function view(id){
 const nav=[...document.querySelectorAll(".nav")].find(x=>x.dataset.view===id);
 if(!nav)return;
 document.querySelectorAll(".view").forEach(x=>x.classList.toggle("active",x.id===id));
 document.querySelectorAll(".nav").forEach(x=>{x.classList.toggle("active",x===nav);if(x===nav)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current")});
 $("crumb").textContent=nav.textContent.trim().replace(/^\S+\s+/,"");
 document.querySelector(".sidebar").classList.remove("open");
 $("mobile-menu").setAttribute("aria-expanded","false");
 if(id==="history")loadHistory();if(id==="research")loadModels();
 try{history.replaceState(null,"","#"+id)}catch{}
 window.scrollTo(0,0)
}
document.querySelectorAll(".nav").forEach(el=>el.onclick=()=>view(el.dataset.view));document.querySelector(".brand").onclick=e=>{e.preventDefault();view("overview")};
document.querySelectorAll("[data-open]").forEach(el=>el.onclick=()=>view(el.dataset.open));
$("mobile-menu").onclick=()=>{const open=document.querySelector(".sidebar").classList.toggle("open");$("mobile-menu").setAttribute("aria-expanded",String(open))};
document.addEventListener("keydown",e=>{if(e.key==="Escape"){document.querySelector(".sidebar").classList.remove("open");$("mobile-menu").setAttribute("aria-expanded","false")}});
if(location.hash.slice(1) && document.getElementById(location.hash.slice(1))?.classList.contains("view"))view(location.hash.slice(1));
async function runRequirement(){
 const d=await api("requirement-demo");requirementDemo=d;
 $("requirement-text").textContent=d.requirement;
 const count=(r)=>r.results.filter(x=>x.status==="passed").length;
 const total=d.cases.length, before=count(d.before),after=count(d.after);
 $("before-pass").textContent=before+"/"+total;
 $("after-pass").textContent=after+"/"+total;
 $("before-bar").style.width=(total?before/total*100:0)+"%";
 $("after-bar").style.width=(total?after/total*100:0)+"%";
 $("before-gate").textContent=d.gate_before==="passed"?"Requirement passed":"Requirement failed";
 $("after-gate").textContent=d.gate_after==="passed"?"Requirement passed":"Requirement failed";
 $("verification-status").textContent="Checks run";
 $("verification-status").className="tag passed";
 $("requirement-results").innerHTML='<div class="proof-case"><strong>Test input</strong><span>Original</span><span>Corrected</span></div>'+d.cases.map((c,i)=>{
 const b=d.before.results[i],a=d.after.results[i];
 return '<div class="proof-case"><strong title="'+esc(c.name)+'">'+esc(c.args[0])+' · '+esc(c.name)+'</strong><span class="tag '+esc(b?.status||"neutral")+'">'+esc(b?.status||"not run")+'</span><span class="tag '+esc(a?.status||"neutral")+'">'+esc(a?.status||"not run")+'</span></div>'
 }).join("");
 $("inspect-requirement").disabled=false;
}
$("requirement-run").onclick=()=>action($("requirement-run"),runRequirement);
$("hero-verify").onclick=()=>action($("hero-verify"),async()=>{await runRequirement();document.querySelector(".verification-grid").scrollIntoView({behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"start"})});
$("inspect-requirement").onclick=()=>action($("inspect-requirement"),async()=>{if(!requirementDemo)await runRequirement();setSource(requirementDemo.source,"checkout.py");$("previous").value=requirementDemo.source;$("current").value=requirementDemo.fixed;$("cases").value=JSON.stringify(requirementDemo.cases,null,2);view("workspace");await runAnalysis()});

function download(name,data,type="application/json"){const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function findingRows(items){return items.length?items.map(f=>'<div class="finding"><div><span class="tag '+esc(f.severity)+'">'+esc(f.severity)+'</span><div><small>'+esc(f.rule)+' · L'+esc(f.line)+'</small></div></div><div><h3>'+esc(f.title)+'</h3><small>'+esc(f.file)+'</small><div class="evidence">'+esc(f.evidence)+'</div><p>'+esc(f.recommendation)+'</p></div></div>').join(""):'<div class="empty">No findings match the selected filter. This is not proof that the code is defect-free.</div>'}
function renderFindings(){if(!last)return;const v=$("severity").value;$("findings").className="";$("findings").innerHTML=findingRows(last.findings.filter(f=>v==="all"||f.severity===v))}
function renderReport(r){last=r;remember(r);$("metric-count").textContent=r.findings.length;$("metric-high").textContent=r.counts.critical+r.counts.high;$("metric-risk").textContent=r.prediction?r.prediction.score+"%":"N/A";$("metric-risk-note").textContent=r.prediction?r.prediction.band+" · Random Forest":"Fix syntax first";$("metric-tests").textContent=r.test_candidates;$("risk-label").textContent=r.prediction?r.prediction.score+"%":"N/A";$("gauge").style.setProperty("--score",(r.prediction?.score||0)+"%");$("risk-band").textContent=r.prediction?r.prediction.band+" risk signal":"Syntax error";$("risk-method").textContent=r.prediction?.explanation_method||"Prediction skipped";const c=r.prediction?.contributions||[];const max=Math.max(.01,...c.map(x=>Math.abs(x.impact)));$("features").innerHTML=c.slice(0,5).map(x=>'<div class="feature-row"><span title="'+esc(x.feature)+'">'+esc(x.feature.replaceAll("_"," "))+'</span><div class="bar"><i class="'+(x.impact<0?"negative":"")+'" style="width:'+Math.abs(x.impact)/max*100+'%"></i></div><span>'+esc((x.impact>=0?"+":"")+x.impact.toFixed(2))+'</span></div>').join("");$("report").disabled=false;$("csv").disabled=false;renderFindings()}
async function runAnalysis(){renderReport(await api("analyze",state()));toast("Analysis complete.")}
$("analyze").onclick=()=>action($("analyze"),runAnalysis);
$("severity").onchange=renderFindings;
$("report").onclick=()=>{if(last)download("testmind-report.json",JSON.stringify(last,null,2))};
$("csv").onclick=()=>{if(!last)return;const fields=["file","line","rule","severity","title","recommendation"];const safe=v=>'"'+String(v??"").replace(/^[=+@\-\t\r]/,"'$&").replaceAll('"','""')+'"';download("testmind-findings.csv",[fields.join(","),...last.findings.map(x=>fields.map(f=>safe(x[f])).join(","))].join("\n"),"text/csv")};
$("file").onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>120000){toast("Maximum file size is 120 KB.",true);return}setSource(await f.text(),f.name);toast("Source loaded. Run analysis.");e.target.value=""};
async function getDemo(){if(!demo)demo=await api("demo");return demo}
$("demo").onclick=()=>action($("demo"),async()=>{const d=await getDemo();setSource(d.source,"example.py");await runAnalysis()});
function readCases(){const cases=JSON.parse($("cases").value);if(!Array.isArray(cases))throw Error("Test cases must be a JSON array.");return cases}
$("generate").onclick=()=>action($("generate"),async()=>{const r=await api("generate",state());$("cases").value=JSON.stringify(r.cases,null,2);toast(r.cases.length+" test candidates generated. Confirm expectations.")});
$("example-tests").onclick=()=>action($("example-tests"),async()=>{const d=await getDemo();setSource(d.source,"example.py");$("cases").value=JSON.stringify(d.cases,null,2);toast("Loaded confirmed example inputs and expected values.")});
$("export-tests").onclick=()=>action($("export-tests"),async()=>{const r=await api("export-tests",{...state(),cases:readCases()});download("test_source.py",r.code,"text/x-python")});
function testResult(r,title){const counts={passed:0,failed:0,skipped:0};for(const x of r.results||[])counts[x.status]=(counts[x.status]||0)+1;return '<h3>'+esc(title)+'</h3><div class="summary"><span>'+counts.passed+' passed</span><span>'+counts.failed+' failed</span><span>'+counts.skipped+' skipped</span></div>'+(r.error?'<div class="notice">'+esc(r.error)+'</div>':'')+(r.coverage?'<div class="coverage"><strong>'+esc(r.coverage.percent??"N/A")+'% traced lines</strong><p>'+esc(r.coverage.kind)+'</p><p>Unexecuted lines: '+esc(r.coverage.missing.join(", ")||"None")+'</p></div>':'')+(r.results||[]).map(x=>'<div class="result-row"><div><strong>'+esc(x.name)+'</strong><p>'+esc(x.detail)+'</p></div><span class="tag '+esc(x.status)+'">'+esc(x.status)+'</span></div>').join("")}
$("run-tests").onclick=()=>action($("run-tests"),async()=>{const r=await api("run",{...state(),cases:readCases()});$("test-results").className="";$("test-results").innerHTML=testResult(r,"Docker execution")});
$("run-demo").onclick=()=>action($("run-demo"),async()=>{const r=await api("demo-run");$("test-results").className="";$("test-results").innerHTML='<p class="notice">'+esc(r.mode)+'</p>'+testResult(r.before,"Original implementation")+testResult(r.after,"Corrected implementation")});
$("example-compare").onclick=()=>action($("example-compare"),async()=>{const d=await getDemo();$("previous").value=d.source;$("current").value=d.fixed;toast("Before and after revisions loaded.")});
$("compare-current").onclick=()=>$("current").value=$("source").value;
$("compare-run").onclick=()=>action($("compare-run"),async()=>{const r=await api("compare",{previous:$("previous").value,source:$("current").value,filename:"revision.py"});$("comparison").className="panel-body";$("comparison").innerHTML='<div class="summary"><span>Before: '+r.before.findings.length+' findings</span><span>After: '+r.after.findings.length+' findings</span></div><h3>Reduced finding counts</h3><p>'+esc(r.resolved.map(x=>x.rule+" × "+x.count).join(", ")||"None")+'</p><h3 style="margin-top:12px">New finding counts</h3><p>'+esc(r.new.map(x=>x.rule+" × "+x.count).join(", ")||"None")+'</p><div class="notice" style="margin-top:14px">'+esc(r.note)+'</div>'+findingRows(r.after.findings)});
$("zip").onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>2500000){toast("ZIP exceeds 2.5 MB upload limit.",true);return}$("project-results").textContent="Analysing archive…";try{const data=await f.arrayBuffer();const bytes=new Uint8Array(data);let binary="";for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));const r=await api("archive",{content:btoa(binary)});$("project-results").className="panel-body";$("project-results").innerHTML='<div class="summary"><span>'+r.files.length+' files</span><span>'+r.total_findings+' findings</span></div>'+r.files.map(f=>'<details class="match"><summary>'+esc(f.file)+' · '+f.findings.length+' findings</summary>'+findingRows(f.findings)+'</details>').join("")}catch(err){$("project-results").textContent=err.message;toast(err.message,true)}e.target.value=""};
$("ask").onclick=()=>action($("ask"),async()=>{const q=$("question").value.trim();if(!q)throw Error("Enter a question first.");const r=await api("retrieve",{...state(),question:q,consent:$("llm-consent").checked});$("retrieval").className="";$("retrieval").innerHTML='<p style="margin-top:15px">'+esc(r.method)+' · '+esc(r.note)+'</p>'+(r.answer?'<div class="match"><h3>Generated answer</h3><p style="white-space:pre-wrap">'+esc(r.answer)+'</p></div>':'')+(r.matches.length?r.matches.map(m=>'<div class="match"><strong>'+esc(m.ref)+'</strong><p>Similarity '+esc(m.similarity)+'</p><pre>'+esc(m.text)+'</pre></div>').join(""):'<div class="empty">No sufficiently relevant context found.</div>')});
async function loadModels(){try{const d=await api("models");const keys=["accuracy","precision","recall","f1","roc_auc","pr_auc","group_cv_f1"];$("model-results").className="panel panel-body";$("model-results").innerHTML='<h2>Evaluation dataset</h2><p>'+esc(d.dataset)+'</p><div class="summary" style="margin-top:12px"><span>'+d.samples+' rows</span><span>'+d.training_rows+' train</span><span>'+d.test_rows+' held-out</span></div><div class="notice">'+esc(d.limitations)+'</div><h2>Model comparison</h2><div class="table-wrap"><table><thead><tr><th>Model</th>'+keys.map(k=>'<th>'+esc(k.replaceAll("_"," "))+'</th>').join("")+'</tr></thead><tbody>'+Object.entries(d.models).map(([name,m])=>'<tr><td>'+esc(name)+'</td>'+keys.map(k=>'<td>'+Number(m[k]).toFixed(3)+'</td>').join("")+'</tr>').join("")+'</tbody></table></div><h2 style="margin-top:22px">Confusion matrices</h2><div class="two-grid" style="margin-top:12px">'+Object.entries(d.models).map(([name,m])=>'<div class="match"><h3>'+esc(name)+'</h3><table><tr><th>Actual / predicted</th><th>Clean</th><th>Defect</th></tr><tr><td>Clean</td><td>'+m.confusion_matrix[0][0]+'</td><td>'+m.confusion_matrix[0][1]+'</td></tr><tr><td>Defect</td><td>'+m.confusion_matrix[1][0]+'</td><td>'+m.confusion_matrix[1][1]+'</td></tr></table></div>').join("")+'</div><h2>Held-out permutation importance</h2><div class="feature-bars">'+d.importance.slice(0,10).map(x=>'<div class="feature-row"><span>'+esc(x.feature.replaceAll("_"," "))+'</span><div class="bar"><i class="'+(x.value<0?"negative":"")+'" style="width:'+Math.min(100,Math.abs(x.value)*500)+'%"></i></div><span>'+x.value.toFixed(3)+'</span></div>').join("")+'</div><p style="margin-top:18px">Test groups: '+esc(d.test_groups.join(", "))+' · XGBoost '+(d.xgboost_available?"enabled":"optional dependency not installed")+'</p>'; }catch(e){$("model-results").textContent=e.message;toast(e.message,true)}}
$("load-models").onclick=()=>action($("load-models"),loadModels);
async function loadHistory(){try{const rows=hosted?browserHistory:await api("history");$("history-results").innerHTML=rows.length?'<div class="table-wrap"><table><thead><tr><th>File</th><th>Analysed</th><th>Findings</th><th>Risk score</th><th>Report</th></tr></thead><tbody>'+rows.map(x=>'<tr><td>'+esc(x.filename)+'</td><td>'+esc(new Date(x.created).toLocaleString())+'</td><td>'+x.report.findings.length+'</td><td>'+esc(x.report.prediction?.score??"N/A")+'</td><td><button class="secondary history-download" data-id="'+x.id+'">JSON</button></td></tr>').join("")+'</tbody></table></div>':'<div class="empty">No saved analyses.</div>';document.querySelectorAll(".history-download").forEach(el=>el.onclick=()=>{const x=rows.find(r=>r.id===Number(el.dataset.id));download("analysis-"+x.id+".json",JSON.stringify(x,null,2))})}catch(e){$("history-results").textContent=e.message}}
$("refresh-history").onclick=()=>action($("refresh-history"),loadHistory);
$("clear-history").onclick=()=>{if(confirm("Remove all local analysis history?"))action($("clear-history"),async()=>{if(hosted){browserHistory=[];try{sessionStorage.removeItem("tm-history")}catch{}}else await api("history",undefined,"DELETE");await loadHistory();toast("History cleared.")})};
(async()=>{try{const health=await api("health");hosted=Boolean(health.hosted);$("overview-mode").textContent="Downloadable tools";if(hosted){restoreHistory();document.querySelector(".local").textContent="Hosted demo";$("history-description").textContent="Recent summaries saved in this browser session only. No shared server history.";$("run-tests").disabled=true;$("run-tests").title="Use the local Docker installation to execute uploaded code";$("llm-consent").disabled=true;$("llm-consent").parentElement.title="External LLM calls are disabled in the public demo";$("hosting-note").hidden=false;}$("status").textContent="Backend online";$("system-dot").style.background="var(--green)";$("runner").textContent=health.runner;const d=await getDemo();setSource(d.source,"example.py");$("previous").value=d.source;$("current").value=d.fixed;$("cases").value=JSON.stringify(d.cases,null,2);if(location.hash==="#workspace")renderReport(await api("analyze",state()));}catch(e){$("status").textContent="Backend unavailable";$("overview-mode").textContent="Backend unavailable";toast(e.message,true)}})();

let liveTimer, liveSeq=0, liveRepair=null;
const sample="def calculate_total(price)\n    return price * 1.18";
function scheduleLive(delay=350){
 clearTimeout(liveTimer);const seq=++liveSeq;liveRepair=null;$("live-fix-panel").hidden=true;
 $("live-state").textContent="Checking…";$("live-count").textContent="—";
 liveTimer=setTimeout(async()=>{
 const source=$("live-source").value;
 if(!source.trim()){$("live-state").textContent="Enter Python source";$("live-findings").textContent="No code to analyse.";$("live-count").textContent="0";return}
 if(source.length>120000){$("live-state").textContent="Source too large";return}
 try{
 const r=await api("live-check",{source,filename:"live-example.py"});if(seq!==liveSeq)return;
 $("live-state").textContent=r.syntax_ok?"Syntax valid · analysis complete":"Syntax error detected";
 $("live-count").textContent=r.findings.length+" finding"+(r.findings.length===1?"":"s");
 $("live-findings").innerHTML=r.findings.length?r.findings.map(f=>'<div class="live-issue"><span class="tag '+esc(f.severity)+'">'+esc(f.severity)+'</span><small>Line '+esc(f.line)+'</small><h3>'+esc(f.title)+'</h3><p>'+esc(f.evidence)+'</p><p>'+esc(f.recommendation)+'</p></div>').join(""):'<div class="live-clear"><strong>✓ No findings in this scan</strong><p>Syntax passes and no supported risk patterns were detected. Tests are still needed.</p></div>';
 if(r.fix){liveRepair={source,fix:r.fix};$("live-diff").textContent=r.fix.diff;$("live-fix-panel").hidden=false}
 }catch(e){if(seq===liveSeq){$("live-state").textContent="Analysis unavailable";$("live-findings").textContent=e.message}}
 },delay)
}
$("live-source").addEventListener("input",()=>scheduleLive());
$("live-reset").onclick=()=>{$("live-source").value=sample;scheduleLive(0)};
$("live-apply").onclick=()=>{if(liveRepair && liveRepair.source===$("live-source").value){$("live-source").value=liveRepair.fix.fixed;scheduleLive(0)}};
scheduleLive(0);
