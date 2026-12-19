import {useEffect,useMemo,useState} from 'react';

type Metrics={resources:number;average_quality:number;validation_runs:number;invalid_runs:number};
type Resource={id:string;resourceType:string;quality_score:number;created_at:string};
type Issue={code:string;message:string;severity?:string;rule_id?:string;category?:string;explanation?:string;remediation?:string};
type Validation={valid:boolean;score:number;dimensions?:Record<string,number>;issues:Issue[];profile?:{name:string;version:string;description?:string;categories?:string[]}};
type RuleConfig={configuration_version:string;catalog_version:string;override_count:number;rules:{code:string;rule_id:string;category:string;enabled:boolean;can_disable:boolean;severity_override?:string|null}[]};
type Regression={corpus_version:string;resource_count:number;baseline_profile:string;comparison_profile:string;summary:{introduced_errors:number;resolved_errors:number;introduced_warnings:number;resolved_warnings:number;validity_flips:number;average_score_delta:number;regression_detected:boolean};impact:{introduced_errors:{resource_id:string;code:string;message:string}[];resolved_errors:{resource_id:string;code:string;message:string}[];introduced_warnings:{resource_id:string;code:string;message:string}[];resolved_warnings:{resource_id:string;code:string;message:string}[];validity_flips:{resource_id:string;baseline_valid:boolean;comparison_valid:boolean}[]};interpretation:string;results:Comparison[]};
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
 const [ruleConfig,setRuleConfig]=useState<RuleConfig|null>(null);
 const [regression,setRegression]=useState<Regression|null>(null);
 const [regressionBusy,setRegressionBusy]=useState(false);
 const [regressionError,setRegressionError]=useState('');
 useEffect(()=>{Promise.all([fetch(`${API}/api/v1/metrics`).then(r=>{if(!r.ok)throw Error();return r.json()}),fetch(`${API}/api/v1/resources`).then(r=>{if(!r.ok)throw Error();return r.json()})]).then(([m,rows])=>{setMetrics(m);setResources(rows);setStatus('Live API connected')}).catch(()=>setStatus('API unavailable — start the API service'))},[]);
 useEffect(()=>{fetch(`${API}/api/v1/rules`).then(r=>{if(!r.ok)throw Error();return r.json()}).then(setRuleConfig).catch(()=>setRuleConfig(null))},[]);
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
 async function runRegression(){
  setRegression(null);setRegressionError('');
  if(baseline===comparison){setRegressionError('Choose two different validation profiles.');return}
  setRegressionBusy(true);
  try{
   const response=await fetch(`${API}/api/v1/regression?baseline_profile=${encodeURIComponent(baseline)}&comparison_profile=${encodeURIComponent(comparison)}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
   const body=await response.json();
   if(!response.ok)throw Error(body.detail||`Request failed (${response.status})`);
   setRegression(body);
  }catch(e){setRegressionError(e instanceof Error?e.message:'Unable to run regression suite. Check API connectivity.')}
  finally{setRegressionBusy(false)}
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
  <section className="panel governance-panel"><div className="panelhead"><div><h2>Validation rule governance</h2><p>Effective deployment configuration · Read-only</p></div><span>v1.1</span></div>{ruleConfig?<><div className="governance-summary"><div><small>RULE CONFIGURATION</small><strong>{ruleConfig.configuration_version}</strong></div><div><small>CATALOGUE VERSION</small><strong>{ruleConfig.catalog_version}</strong></div><div><small>ACTIVE RULES</small><strong>{ruleConfig.rules.filter(r=>r.enabled).length}/{ruleConfig.rules.length}</strong></div><div><small>OVERRIDES</small><strong>{ruleConfig.override_count}</strong></div></div><p className="governance-note">Overrides are managed through the backend FHIR_RULE_OVERRIDES deployment environment variable, not from this dashboard.</p></>:<p className="empty-inline">Rule configuration endpoint unavailable. Confirm the backend has been deployed to v1.1 or later.</p>}</section>
  <section className="panel regression-panel"><div className="panelhead"><div><h2>Validation regression suite</h2><p>Run the synthetic corpus across the selected baseline and comparison profiles.</p></div><span>v1.2</span></div><div className="synthetic-notice"><strong>Synthetic regression scenarios</strong><p>These are fictional test records, not live patient data. The suite intentionally includes invalid examples to demonstrate validator behaviour:</p><ul><li><b>regression-patient-valid</b> — valid synthetic Patient</li><li><b>regression-patient-future-date</b> — intentionally future-dated birthDate (2099-01-01)</li><li><b>regression-observation-unit-mismatch</b> — heart-rate code paired with a mismatched unit</li><li><b>regression-encounter-invalid-period</b> — Encounter period with end before start</li></ul><p>Findings from these cases are expected demonstrations, not evidence of errors in real patient records.</p></div><div className="action-row"><button onClick={runRegression} disabled={regressionBusy||baseline===comparison}>{regressionBusy?'Running regression…':'Run regression suite'}</button><span>4 versioned synthetic resources · No persistence</span></div>{regressionError&&<p className="error">{regressionError}</p>}{regression&&<><div className="governance-summary"><div><small>INTRODUCED ERRORS</small><strong className={regression.summary.introduced_errors?'negative':''}>{regression.summary.introduced_errors}</strong></div><div><small>RESOLVED ERRORS</small><strong className="positive">{regression.summary.resolved_errors}</strong></div><div><small>VALIDITY FLIPS</small><strong>{regression.summary.validity_flips}</strong></div><div><small>AVERAGE SCORE DELTA</small><strong>{signed(regression.summary.average_score_delta)}</strong></div></div><p className="governance-note">{regression.interpretation}</p><div className="regression-resource-list"><h3>Per-resource results</h3><p className="governance-note">Expand a synthetic resource to inspect how each profile evaluated it and which diagnostics changed.</p>{regression.results.map((item)=><details className="regression-resource" key={item.resource.id||item.resource.resourceType}><summary><span><b>{item.resource.id||'Unidentified resource'}</b><small>{item.resource.resourceType||'FHIR resource'} · {item.validity.baseline?'Baseline valid':'Baseline invalid'} → {item.validity.comparison?'Comparison valid':'Comparison invalid'}</small></span><span className="regression-resource-score">{item.score_comparison.baseline} → {item.score_comparison.comparison} <small>({signed(item.score_comparison.delta)})</small></span></summary><div className="regression-resource-body"><div className="regression-profile-grid"><div><b>{regression.baseline_profile}</b><span className={item.validity.baseline?'valid':'invalid'}>{item.validity.baseline?'Valid':'Invalid'} · Score {item.score_comparison.baseline}</span></div><div><b>{regression.comparison_profile}</b><span className={item.validity.comparison?'valid':'invalid'}>{item.validity.comparison?'Valid':'Invalid'} · Score {item.score_comparison.comparison}</span></div></div><div className="regression-diagnostic-grid"><section><h4>Added · {item.diagnostic_changes.added.length}</h4><IssueList items={item.diagnostic_changes.added} empty="No added diagnostics."/></section><section><h4>Removed · {item.diagnostic_changes.removed.length}</h4><IssueList items={item.diagnostic_changes.removed} empty="No removed diagnostics."/></section><section><h4>Unchanged · {item.diagnostic_changes.unchanged.length}</h4><IssueList items={item.diagnostic_changes.unchanged} empty="No unchanged diagnostics."/></section></div></div></details>)}</div><div className="regression-results"><h3>Introduced errors</h3>{regression.impact.introduced_errors.length?regression.impact.introduced_errors.map((x,i)=><p key={x.resource_id+x.code+i}><b>{x.resource_id}</b> · {x.code} — {x.message}</p>):<p className="empty-inline">No newly introduced errors.</p>}<h3>Resolved errors</h3>{regression.impact.resolved_errors.length?regression.impact.resolved_errors.map((x,i)=><p key={x.resource_id+x.code+i}><b>{x.resource_id}</b> · {x.code} — {x.message}</p>):<p className="empty-inline">No resolved errors.</p>}</div></>}</section>
  {result&&<section className="results">
   <div className="results-heading"><div><p className="eyebrow">COMPARISON RESULTS</p><h2>{result.resource.resourceType||'FHIR'} · {result.resource.id||'Unidentified resource'}</h2></div><button className="secondary" onClick={exportReport}>Export JSON report ↓</button></div>
   <div className="summary-grid"><article><small>BASELINE SCORE · {baseline}</small><strong>{result.score_comparison.baseline}</strong><span className={result.validity.baseline?'valid':'invalid'}>{result.validity.baseline?'Valid':'Invalid'}</span></article><article><small>COMPARISON SCORE · {comparison}</small><strong>{result.score_comparison.comparison}</strong><span className={result.validity.comparison?'valid':'invalid'}>{result.validity.comparison?'Valid':'Invalid'}</span></article><article><small>SCORE DELTA</small><strong className={result.score_comparison.delta>=0?'positive':'negative'}>{signed(result.score_comparison.delta)}</strong><span>Comparison minus baseline</span></article><article><small>DIAGNOSTIC CHANGES</small><strong>{result.diagnostic_changes.added.length+result.diagnostic_changes.removed.length}</strong><span>{result.diagnostic_changes.added.length} added · {result.diagnostic_changes.removed.length} removed</span></article></div>
   <div className="panel"><div className="panelhead"><div><h2>Quality dimension changes</h2><p>Comparison score minus baseline score</p></div></div><div className="dimension-grid">{Object.entries(result.score_comparison.dimension_deltas||{}).map(([name,delta])=><div className="dimension" key={name}><span>{name.replace(/_/g,' ')}</span><strong className={delta>=0?'positive':'negative'}>{signed(delta)}</strong></div>)}</div></div>
   <div className="change-grid"><section className="panel"><div className="panelhead"><div><h2>Added diagnostics</h2><p>Only in {comparison}</p></div><span className="count added">{result.diagnostic_changes.added.length}</span></div><IssueList items={result.diagnostic_changes.added} empty="No additional diagnostics."/></section><section className="panel"><div className="panelhead"><div><h2>Removed diagnostics</h2><p>Only in {baseline}</p></div><span className="count removed">{result.diagnostic_changes.removed.length}</span></div><IssueList items={result.diagnostic_changes.removed} empty="No diagnostics were removed."/></section><section className="panel full-width"><div className="panelhead"><div><h2>Unchanged diagnostics</h2><p>Present in both profiles</p></div><span className="count">{result.diagnostic_changes.unchanged.length}</span></div><IssueList items={result.diagnostic_changes.unchanged} empty="No shared diagnostics."/></section></div>
   <p className="interpretation">{result.interpretation}</p>
  </section>}
  <section className="panel inventory"><div className="panelhead"><div><h2>Resource inventory</h2><p>Most recently ingested resources</p></div><span>FHIR R4</span></div><table><thead><tr><th>Resource ID</th><th>Type</th><th>Quality</th><th>Created</th></tr></thead><tbody>{resources.map(r=><tr key={r.id}><td>{r.id}</td><td><span className="tag">{r.resourceType}</span></td><td>{r.quality_score}%</td><td>{new Date(r.created_at).toLocaleString()}</td></tr>)}{resources.length===0&&<tr><td colSpan={4} className="empty">No resources yet. Load synthetic samples using the API.</td></tr>}</tbody></table></section>
  <footer>Demo environment · Synthetic data only · Not for clinical use</footer>
 </main>
}
