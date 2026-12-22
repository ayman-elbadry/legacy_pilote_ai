import {useQuery} from '@tanstack/react-query';
import {api} from '../services/api';
import type {Migration,Progress} from '../types';

const labels:Record<string,string>={legacy_analyst:'Legacy Analyst',migration_planner:'Migration Planner',code_transformer:'Code Transformer',regression_verifier:'Regression Verifier'};
export default function MigrationProgress({migration}:{migration:Migration}){
  const result=useQuery({queryKey:['progress',migration.id],queryFn:()=>api<Progress>(`/migrations/${migration.id}/progress`),refetchInterval:['completed','candidate_ready','cancelled','incomplete','human_review_required'].includes(migration.status)?false:1500});
  const data=result.data;
  return <section className="panel migration-progress"><div className="panel-heading"><div><h2>{migration.state.project_name||'Progression enregistrée'}</h2><p className="muted">Python {migration.state.source_version||'2.7'} → {migration.state.target_version||'3'} · {data?.files??migration.state.file_count??'—'} fichiers</p></div><strong>{data?`${data.progress} %`:'—'}</strong></div>
    <progress aria-label="Tâches réellement terminées" max={data?.tasks||1} value={data?.tasks_completed||0}/><p className="muted">{data?.tasks_completed??0}/{data?.tasks??0} tâches traitées. Une conversion syntaxique seule ne valide pas le comportement.</p>
    <div className="stat-grid compact">{[['Tentatives',data?.attempts??migration.state.iteration_count],['Tokens mesurés',(data?.tokens??migration.state.token_usage).toLocaleString('fr-FR')],['Appels LLM enregistrés',data?.llm_calls??'—'],['Durée active mesurée',`${(data?.active_seconds??migration.state.execution_time).toFixed(1)} s`]].map(([label,value])=><div className="stat" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
    <div className="agent-grid">{Object.entries(labels).map(([key,label])=><div className="agent-card" key={key}><h3>{label}</h3><span className={`badge ${data?.agents[key]==='COMPLETED'?'success':''}`}>{data?.agents[key]||'WAITING'}</span></div>)}</div>
    {migration.state.blocked_reason&&<div className="alert"><strong>{migration.state.blocked_reason.kind==='quota'?'Quota du fournisseur atteint':migration.state.blocked_reason.kind}</strong><p>{migration.state.blocked_reason.message||'Progression conservée. Une intervention est nécessaire.'}</p>{migration.state.blocked_reason.retry_after!=null&&<p>Délai communiqué par le fournisseur : {migration.state.blocked_reason.retry_after} s. Reprendre lorsque le quota est disponible.</p>}</div>}
    {result.error&&<div role="alert">{String(result.error)}</div>}
  </section>;
}
