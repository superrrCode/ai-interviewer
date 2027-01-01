type State = Record<string,number>;
type Delivery = {key:string;operation:string;order:string;outcome:string;transport:string};
type Failure = {rule:string;expected:string|number|boolean;actual:string|number|boolean};
type Verdict = {state:State;deliveries:Delivery[];failures:Failure[];trace:{events:number;effects:number;duplicate_effects:number;corrupt:number}};
type Scenario = {id:string;title:string;detail:string;expected:State;baseline:Verdict;candidate:Verdict;status:string};
type Audit = {reconciled:boolean;violations:number};
type Report = {version:string;seed:number;gate:string;counts:Record<string,number>;scenarios:Scenario[];java_audit?:Record<string,Audit>};
const get = <T extends HTMLElement>(id:string):T => {
  const value=document.getElementById(id);
  if(!value) throw new Error("Missing element: "+id);
  return value as T;
};
const el = <K extends keyof HTMLElementTagNameMap>(tag:K,text?:string,cls?:string):HTMLElementTagNameMap[K] => {
  const node=document.createElement(tag);
  if(text!==undefined) node.textContent=text;
  if(cls) node.className=cls;
  return node;
};
const labels:Record<string,string>={stock:"Inventory units",refund:"Refunded (cents)",refund_count:"Refund effects",ship_count:"Ship effects"};
let latest:Report|null=null;
const candidate=get<HTMLSelectElement>("candidate");
const runButton=get<HTMLButtonElement>("run-button");
const exportButton=get<HTMLButtonElement>("export");
const error=get<HTMLElement>("error");
function render(report:Report):void {
  latest=report;
  const gate=get<HTMLElement>("gate");
  gate.className="gate "+report.gate.toLowerCase();
  gate.replaceChildren(el("span","RELEASE DECISION"),el("strong",report.gate),
    el("p",report.gate==="ALLOW"?"All fixture invariants passed.":"A business invariant or baseline check failed."));
  get("pass").textContent=String(report.counts.PASS);
  get("regressions").textContent=String(report.counts.REGRESSION);
  get("invalid").textContent=String(report.counts.INVALID_BASELINE);
  const container=get("scenario-list"); container.replaceChildren();
  for(const scenario of report.scenarios){
    const details=el("details",undefined,"scenario");
    details.open=scenario.status!=="PASS";
    const summary=el("summary");
    const heading=el("div"); heading.append(el("h3",scenario.title),el("p",scenario.detail));
    summary.append(heading,el("span",scenario.status.replaceAll("_"," "),"status "+scenario.status.toLowerCase()));
    const detail=el("div",undefined,"detail");
    detail.append(el("h4","Committed business state"));
    const wrap=el("div",undefined,"tablewrap"), table=el("table"), head=el("thead"), header=el("tr");
    for(const col of ["Invariant","Expected","Baseline","Candidate"]) header.append(el("th",col));
    head.append(header); table.append(head);
    const tbody=el("tbody");
    for(const [key,expected] of Object.entries(scenario.expected)){
      const row=el("tr");
      row.append(el("td",labels[key]??key),el("td",String(expected)),
        el("td",String(scenario.baseline.state[key]),scenario.baseline.state[key]!==expected?"bad":undefined),
        el("td",String(scenario.candidate.state[key]),scenario.candidate.state[key]!==expected?"bad":undefined));
      tbody.append(row);
    }
    table.append(tbody);wrap.append(table);detail.append(wrap);
    if(scenario.candidate.failures.length){
      detail.append(el("h4","Failed checks"));const failures=el("ul",undefined,"failures");
      for(const failure of scenario.candidate.failures) failures.append(el("li",failure.rule+": expected "+failure.expected+"; observed "+failure.actual));
      detail.append(failures);
    }
    detail.append(el("h4","Delivery and effects trace"));
    const trace=el("div",undefined,"trace");
    for(const [name,result] of [["Baseline",scenario.baseline],["Candidate",scenario.candidate]] as const){
      const article=el("article"); article.append(el("h5",name));
      result.deliveries.forEach((d,i)=>article.append(el("p",String(i+1)+". "+d.operation+" / "+d.key+" — "+d.outcome+" ("+d.transport+")")));
      article.append(el("p","Native audit: "+result.trace.effects+" effects, "+result.trace.duplicate_effects+" duplicate, "+result.trace.corrupt+" corrupt."));
      trace.append(article);
    }
    detail.append(trace);
    if(report.java_audit){
      const audit=report.java_audit[scenario.id+":candidate"];
      detail.append(el("p","Java ledger reconciliation: "+(audit.reconciled?"matched":"mismatch")+"; "+audit.violations+" invariant violations.","java-result"));
    }
    details.append(summary,detail);container.append(details);
  }
  exportButton.disabled=false;
}
async function compare():Promise<void>{
  runButton.disabled=true;runButton.textContent="Comparing…";error.textContent="";
  exportButton.disabled=true;
  try{
    const res=await fetch("/api/releases/evaluate",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({candidate:candidate.value,seed:Number(get<HTMLInputElement>("seed").value),java_audit:get<HTMLInputElement>("java").checked})});
    if(!res.ok) throw new Error("Comparison failed (HTTP "+res.status+"). Check the fixture seed or Java availability.");
    render(await res.json() as Report);
  }catch(e){error.textContent=e instanceof Error?e.message:"Comparison failed";exportButton.disabled=!latest;}
  finally{runButton.disabled=false;runButton.textContent="Run comparison →";}
}
get<HTMLFormElement>("run").addEventListener("submit",e=>{e.preventDefault();void compare();});
exportButton.addEventListener("click",()=>{
  if(!latest)return;
  const url=URL.createObjectURL(new Blob([JSON.stringify(latest,null,2)],{type:"application/json"}));
  const a=el("a");a.href=url;a.download="relayproof-"+latest.version+"-"+latest.seed+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
async function init():Promise<void>{
  try{
    const res=await fetch("/api/releases/catalog");if(!res.ok)throw new Error("Catalog unavailable");
    const catalog=await res.json() as {versions:Record<string,string>};
    candidate.replaceChildren(...Object.entries(catalog.versions).map(([key,label])=>{
      const option=el("option",label);option.value=key;return option;
    }));
    candidate.value="all-regressions";
  }catch(e){error.textContent="Could not load candidate catalog.";}
}
void init();
export {};
