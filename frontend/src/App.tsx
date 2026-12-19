import {useEffect,useMemo,useState} from 'react';

type Metrics={resources:number;average_quality:number;validation_runs:number;invalid_runs:number};
type Resource={id:string;resourceType:string;quality_score:number;created_at:string};
type Issue={code:string;message:string;severity?:string;rule_id?:string;category?:string;explanation?:string;remediation?:string};
type Validation={valid:boolean;score:number;dimensions?:Record<string,number>;issues:Issue[];profile?:{name:string;version:string;description?:string;categories?:string[]}};
type Comparison={
 resource:{resourceType?:string;id?:string};
 baseline:Validation;
 comparison:Validation;
 diagnostic_changes:{unchanged:Issue[];added:Issue[];removed:Issue[]};
 score_comparison:{baseline:number;comparison:number;delta:number;dimension_deltas:Record<string,number>};
 validity_changed:boolean;
 validity:{baseline:boolean;comparison:boolean};
 interpretation:string;
};
const API=import.meta.env.VITE_API_URL||'http://localhost:8000';
const profiles=['structural','semantic','terminology','default'];
const examples:Record<string,object>={
 Patient:{resourceType:'Patient',id:'synthetic-comparison-patient',name:[{family:'Example',given:['Avery']}],gender:'unknown',birthDate:'2099-01-01'},
 Observation:{resourceType:'Observation',id:'synthetic-comparison-observation',status:'final',code:{coding:[{system:'http://loinc.org',code:'8867-4',display:'Heart rate'}]},subject:{reference:'Patient/synthetic-patient'},effectiveDateTime:'2026-01-01T10:00:00Z',valueQuantity:{value:72,unit:'beats/min',system:'http://unitsofmeasure.org',code:'beats/min'}},
 Encounter:{resourceType:'Encounter',id:'synthetic-comparison-encounter',status:'finished',class:{system:'http://terminology.hl7.org/CodeSystem/v3-ActCode',code:'AMB'},subject:{reference:'Patient/synthetic-patient'},period:{start:'2026-01-02T10:00:00Z',end:'2026-01-01T10:00:00Z'}}
};
function signed(value:number){return value>0?'+':''+value}
function issueKey(issue:Issue,index:number){return issue.rule_id||issue.code||String(index)}
function IssueList({items,empty}:{items:Issue[];empty:string}){
 if(!items.length)return <p className="empty-inline">{empty}</p>;
 return <div className="issue-list">{items.map((issue,i)=><article className="issue" key={issueKey(issue,i)}><div className="issue-top"><strong>{issue.message||issue.code}</strong><span className={`severity ${(issue.severity||'info').toLowerCase()}`}>{issue.severity||'INFO'}</span></div><div className="issue-meta">{issue.rule_id||issue.code} · {issue.category||'Uncategorised'}</div>{issue.explanation&&<p>{issue.explanation}</p>}{issue.remediation&&<p className="remediation"><b>Suggested action:</b> {issue.remediation}</p>}</article>)}</div>
}
export default function App(){
 const [metrics,setMetrics]=useState<Metrics>({resources:0,average_quality:0,validation_runs:0,invalid_runs:0});
 const [resources,setResources]=useState<Resource[]>([]);
 const [status,setStatus]=useState('Connecting to API…');
 const [sample,setSample]=useState('Patient');
 const [json,setJson]=useState(JSON.stringify(examples.Patient,null,2));
 const [baseline,setBaseline]=useState('structural');
 const [comparison,setComparison]=useState('default');
 const [result,setResult]=useState<Comparison|null>(null);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const [jsonError,setJsonError]=useState('');
 useEffect(()=>{Promise.all([fetch(`${API}/api/v1/metrics`).then(r=>{if(!r.ok)throw Error();return r.json()}),fetch(`${API}/api/v1/resources`).then(r=>{if(!r.ok)throw Error();return r.json()})]).then(([m,rows])=>{setMetrics(m);setResources(rows);setStatus('Live API connected')}).catch(()=>setStatus('API unavailable — start the API service'))},[]);
 const parsed=useMemo(()=>{try{return JSON.parse(json)}catch{return null}},[json]);
 function chooseSample(name:string){setSample(name);setJson(JSON.stringify(examples[name],null,2));setResult(null);setError('');setJsonError('')}
 async function runComparison(){
  setError('');setJsonError('');setResult(null);
  if(baseline===comparison){setError('Choose two different validation profiles.');return}
  if(!parsed||typeof parsed!=='object'||Array.isArray(parsed)){setJsonError('Enter a valid JSON object representing one FHIR resource.');return}
  setBusy(true);
  try{
   const response=await fetch(`${API}/api/v1/compare-profiles?baseline_profile=${encodeURIComponent(baseline)}&comparison_profile=${encodeURIComponent(comparison)}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(parsed)});
   const body=await response.json();
   if(!response.ok)throw Error(body.detail?.message||body.detail||body.message||`Request failed (${response.status})`);
   setResult(body);
  }catch(e){setError(e instanceof Error?e.message:'Unable to compare profiles. Check API connectivity.')}
  finally{setBusy(false)}
 }
 function exportReport(){
  if(!result)return;
  const blob=new Blob([JSON.stringify({generated_at:new Date().toISOString(),comparison:result},null,2)],{type:'application/json'});
  const url=URL.createObjectURL(blob);const anchor=document.createElement('a');anchor.href=url;anchor.download=`fhir-profile-comparison-${result.resource.id||'resource'}.json`;anchor.click();URL.revokeObjectURL(url);
 }
 return <main>
  <header><div><p className="eyebrow">HEALTH DATA ENGINEERING</p><h1>FHIR Quality Console</h1><p className="sub">R4 resource validation and data-quality monitoring</p></div><span className="status">● {status}</span></header>
  <section className="cards"><article><small>INGESTED RESOURCES</small><strong>{metrics.resources}</strong><span>Stored synthetic FHIR resources</span></article><article><small>AVERAGE QUALITY</small><strong>{metrics.average_quality}%</strong><span>Weighted quality score</span></article><article><small>VALIDATION RUNS</small><strong>{metrics.validation_runs}</strong><span>Total validation checks</span></article><article><small>INVALID RUNS</small><strong>{metrics.invalid_runs}</strong><span>Runs with errors</span></article></section>
  <section className="panel compare-panel"><div className="panelhead"><div><h2>Validation profile comparison</h2><p>Run the same resource through two rule profiles and inspect the differences.</p></div><span>v1.0</span></div>
   <div className="controls-grid"><label>Baseline profile<select value={baseline} onChange={e=>setBaseline(e.target.value)}>{profiles.map(p=><option key={p} value={p}>{p}</option>)}</select></label><label>Comparison profile<select value={comparison} onChange={e=>setComparison(e.target.value)}>{profiles.map(p=><option key={p} value={p}>{p}</option>)}</select></label><label>Example resource<select value={sample} onChange={e=>chooseSample(e.target.value)}>{Object.keys(examples).map(p=><option key={p}>{p}</option>)}</select></label></div>
   <label className="json-label">FHIR resource JSON <span>Editable synthetic example</span></label><textarea className="json-editor" spellCheck={false} value={json} onChange={e=>{setJson(e.target.value);setResult(null)}}/>
   {jsonError&&<p className="error">{jsonError}</p>}{error&&<p className="error">{error}</p>}
   <div className="action-row"><button onClick={runComparison} disabled={busy||baseline===comparison}>{busy?'Comparing…':'Compare validation profiles'}</button><span>Read-only · No resource is ingested or modified</span></div>
  </section>
  {result&&<section className="results">
   <div className="results-heading"><div><p className="eyebrow">COMPARISON RESULTS</p><h2>{result.resource.resourceType||'FHIR'} · {result.resource.id||'Unidentified resource'}</h2></div><button className="secondary" onClick={exportReport}>Export JSON report ↓</button></div>
   <div className="summary-grid"><article><small>BASELINE SCORE · {baseline}</small><strong>{result.score_comparison.baseline}</strong><span className={result.validity.baseline?'valid':'invalid'}>{result.validity.baseline?'Valid':'Invalid'}</span></article><article><small>COMPARISON SCORE · {comparison}</small><strong>{result.score_comparison.comparison}</strong><span className={result.validity.comparison?'valid':'invalid'}>{result.validity.comparison?'Valid':'Invalid'}</span></article><article><small>SCORE DELTA</small><strong className={result.score_comparison.delta>=0?'positive':'negative'}>{signed(result.score_comparison.delta)}</strong><span>Comparison minus baseline</span></article><article><small>DIAGNOSTIC CHANGES</small><strong>{result.diagnostic_changes.added.length+result.diagnostic_changes.removed.length}</strong><span>{result.diagnostic_changes.added.length} added · {result.diagnostic_changes.removed.length} removed</span></article></div>
   <div className="panel"><div className="panelhead"><div><h2>Quality dimension changes</h2><p>Comparison score minus baseline score</p></div></div><div className="dimension-grid">{Object.entries(result.score_comparison.dimension_deltas||{}).map(([name,delta])=><div className="dimension" key={name}><span>{name.replaceAll('_',' ')}</span><strong className={delta>=0?'positive':'negative'}>{signed(delta)}</strong></div>)}</div></div>
   <div className="change-grid"><section className="panel"><div className="panelhead"><div><h2>Added diagnostics</h2><p>Only in {comparison}</p></div><span className="count added">{result.diagnostic_changes.added.length}</span></div><IssueList items={result.diagnostic_changes.added} empty="No additional diagnostics."/></section><section className="panel"><div className="panelhead"><div><h2>Removed diagnostics</h2><p>Only in {baseline}</p></div><span className="count removed">{result.diagnostic_changes.removed.length}</span></div><IssueList items={result.diagnostic_changes.removed} empty="No diagnostics were removed."/></section><section className="panel full-width"><div className="panelhead"><div><h2>Unchanged diagnostics</h2><p>Present in both profiles</p></div><span className="count">{result.diagnostic_changes.unchanged.length}</span></div><IssueList items={result.diagnostic_changes.unchanged} empty="No shared diagnostics."/></section></div>
   <p className="interpretation">{result.interpretation}</p>
  </section>}
  <section className="panel inventory"><div className="panelhead"><div><h2>Resource inventory</h2><p>Most recently ingested resources</p></div><span>FHIR R4</span></div><table><thead><tr><th>Resource ID</th><th>Type</th><th>Quality</th><th>Created</th></tr></thead><tbody>{resources.map(r=><tr key={r.id}><td>{r.id}</td><td><span className="tag">{r.resourceType}</span></td><td>{r.quality_score}%</td><td>{new Date(r.created_at).toLocaleString()}</td></tr>)}{resources.length===0&&<tr><td colSpan={4} className="empty">No resources yet. Load synthetic samples using the API.</td></tr>}</tbody></table></section>
  <footer>Demo environment · Synthetic data only · Not for clinical use</footer>
 </main>
}
