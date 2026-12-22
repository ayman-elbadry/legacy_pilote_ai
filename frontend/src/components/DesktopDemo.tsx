import {useEffect, useState} from 'react';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Link} from 'react-router-dom';
import {api, artifactResponse, download, post} from '../services/api';
import type {Migration} from '../types';
import MigrationDiff from './MigrationDiff';

type Side = 'original' | 'migrated';
type Action = 'app' | 'business' | 'gui';
type Run = {id:string; action:Action; status:string; created:number; seconds?:number; passed?:number;
  total?:number; identical_cases?:boolean; error?:string; captures?:string[]};
type Panel = {available:boolean; reason:string|null; runs:Run[]};
type Suite = {tests_run:number; passed:number; errors:number; duration_seconds:number; python_version:string};
type Proof = {validated_at_utc:string; business_before:Suite; business_initial_candidate:Suite; business_final:Suite;
  gui_before:{checks:number;passed:number}; gui_final:{checks:number;passed:number}; module_routes:string[];
  captures:Record<Side,string[]>; platform_verdict:string; active_migration_seconds:number; reported_tokens_total:number};
type Overview = {sides:Partial<Record<Side,Panel>>; recorded_id:string|null; archive:Proof|null;archive_error?:string};
const actions: Record<Action,string> = {app:'Ouvrir la fenêtre',business:'Exécuter les tests métier',gui:'Exécuter les contrôles graphiques'};
const states:Record<string,string> = {starting:'Démarrage',running:'En cours',finished:'Terminé',failed:'Échec',timeout:'Délai dépassé',interrupted:'Interrompu'};
const title = {original:'Application originale',migrated:'Application migrée'};

function Capture({path,label}:{path:string;label:string}){
  const [url,setUrl]=useState(''),[error,setError]=useState('');
  useEffect(()=>{
    let active=true,objectUrl='';
    setUrl('');setError('');
    artifactResponse(path).then(r=>r.blob()).then(blob=>{
      if(active){objectUrl=URL.createObjectURL(blob);setUrl(objectUrl);}
    }).catch(e=>{if(active)setError(String(e));});
    return ()=>{active=false;if(objectUrl)URL.revokeObjectURL(objectUrl);};
  },[path]);
  return <figure>{url?<img src={url} alt={label} loading="lazy"/>:<span>{error||'Chargement de la capture…'}</span>}<figcaption>{label}</figcaption></figure>;
}

function Save({path,label}:{path:string;label:string}){
  const [error,setError]=useState('');
  return <><button className="button secondary" onClick={()=>download(path,path.split('/').at(-1)||'preuve').catch(e=>setError(String(e)))}>{label}</button>{error&&<span role="alert">{error}</span>}</>;
}

function History({runs,base}:{runs:Run[];base:string}){
  const [expanded,setExpanded]=useState<Record<string,boolean>>({});
  return <div>{runs.map(run=>{
    const folder=base+'/runs/'+run.id+'/';
    const ended=!['starting','running'].includes(run.status);
    return <details key={run.id} onToggle={event=>{
      const open=event.currentTarget.open;
      setExpanded(current=>current[run.id]===open?current:{...current,[run.id]:open});
    }}><summary>{actions[run.action]} · {states[run.status]||run.status}{run.total!==undefined&&' · '+run.passed+'/'+run.total}</summary>
      <p>{new Date(run.created*1000).toLocaleString('fr-FR')}{run.seconds!==undefined&&' · '+run.seconds+' s'}</p>
      {run.identical_cases!==undefined&&<p>{run.identical_cases?'Mêmes cas que la référence Python 2.':'La liste des cas diffère de la référence Python 2.'}</p>}
      {run.error&&<p role="alert">{run.error}</p>}{ended&&<div className="button-row"><Save path={folder+'stdout.log'} label="Sortie"/><Save path={folder+'stderr.log'} label="Erreurs"/>
      {run.total!==undefined&&<Save path={folder+(run.action==='gui'?'GUI_RESULTS.json':'business.json')} label="Résultats détaillés"/>}</div>}
      {expanded[run.id]&&!!run.captures?.length&&<div className="desktop-shots">{run.captures.map(name=><Capture key={name} path={folder+name} label={name}/>)}</div>}
    </details>;
  })}</div>;
}

function Archived({proof,base}:{proof:Proof;base:string}){
  const [index,setIndex]=useState(0);
  return <section className="panel"><h2>Recette externe enregistrée</h2><p>{new Date(proof.validated_at_utc).toLocaleString('fr-FR')} · Exécution autorisée sur Windows. Verdict du vérificateur statique : <strong>{proof.platform_verdict}</strong>.</p>
    <div className="table-wrap"><table><thead><tr><th>Version testée</th><th>Métier</th><th>Erreurs métier</th><th>Durée métier</th><th>Interface Tk</th></tr></thead><tbody>
      {([['Original',proof.business_before,proof.gui_before],['Premier candidat',proof.business_initial_candidate,null],['Après correction',proof.business_final,proof.gui_final]] as const).map(([label,suite,gui])=>
        <tr key={label}><th>{label} · {suite.python_version}</th><td>{suite.passed}/{suite.tests_run}</td><td>{suite.errors}</td><td>{suite.duration_seconds.toFixed(1)} s</td><td>{gui?gui.passed+'/'+gui.checks:'Démarrage en échec'}</td></tr>)}
    </tbody></table></div>
    <p>Navigation vérifiée : {proof.module_routes.join(', ')}.</p>
    <h3>Corrections observées</h3><p>Les 54 cas du premier candidat échouaient dès la préparation des données. Les retours externes au transformateur ont conduit à corriger le traitement du texte et des octets UTF-8, le flux CSV et le dictionnaire transmis par les formulaires. Les événements et les diffs conservent aussi les tentatives rejetées.</p>
    <label>Capture enregistrée<select value={index} onChange={e=>setIndex(Number(e.target.value))}>{proof.captures.original.map((name,i)=><option key={name} value={i}>{name}</option>)}</select></label>
    <div className="desktop-shots">{(['original','migrated'] as const).map(side=><Capture key={side} path={base+'/proofs/'+side+'/'+proof.captures[side][index]} label={title[side]+' · '+proof.captures[side][index]}/>)}</div>
    <p>Validation externe du périmètre métier et graphique. La sélection du chemin dans la boîte « Enregistrer sous » reste à vérifier manuellement.</p>
    <div className="button-row"><Save path={base+'/proofs/migrated/project.zip'} label="Télécharger le ZIP validé en externe"/><Save path={base+'/proofs/migrated/report.pdf'} label="Télécharger le rapport de validation"/></div>
  </section>;
}

function LatestComparison({data}:{data:Overview}){
  const latest=(side:Side,action:Action)=>data.sides[side]?.runs.find(run=>run.action===action);
  const results=(['business','gui'] as const).map(action=>({action,original:latest('original',action),migrated:latest('migrated',action)}));
  const complete=results.every(row=>[row.original,row.migrated].every(r=>r?.status==='finished'&&r.identical_cases&&r.passed===r.total));
  const failed=results.some(row=>[row.original,row.migrated].some(r=>r?.status==='failed'));
  const label=(run?:Run)=>!run?'Aucun essai':run.total!==undefined?run.passed+'/'+run.total+' · '+states[run.status]:states[run.status];
  return <section className="panel"><h2>Dernières exécutions sur ce poste</h2>
    <div className="table-wrap"><table><thead><tr><th>Suite</th><th>Original importé</th><th>Candidat de cette migration</th></tr></thead><tbody>{results.map(row=><tr key={row.action}><th>{row.action==='gui'?'Interface Tk':'Métier'}</th><td>{label(row.original)}</td><td>{label(row.migrated)}</td></tr>)}</tbody></table></div>
    <p><strong>{!data.sides.migrated?.available?'Comparaison du candidat indisponible':complete?'Recette externe réussie':failed?'Recette externe en échec':'Recette externe incomplète'}</strong></p>
  </section>;
}

export default function DesktopDemo({projectId,migration}:{projectId:string;migration?:Migration}){
  const base=(migration?'/migrations/'+migration.id:'/projects/'+projectId)+'/desktop-demo';
  const cache=useQueryClient();
  const query=useQuery({queryKey:['desktop-demo',base,migration?.status],queryFn:()=>api<Overview>(base),
    refetchInterval:q=>Object.values(q.state.data?.sides||{}).some(p=>p.runs.some(r=>['starting','running'].includes(r.status)))?3000:false});
  const launch=useMutation({mutationFn:({side,action}:{side:Side;action:Action})=>post(base,{side,action,confirmed:true}),
    onSuccess:()=>cache.invalidateQueries({queryKey:['desktop-demo',base]})});
  function confirmAction(side:Side,action:Action){
    if(window.confirm(title[side]+' — '+actions[action]+' sur une copie auditée sous votre compte Windows ? Les données sont propres à cette session. Ce lancement externe ne fournit pas de sandbox système.'))launch.mutate({side,action});
  }
  return <><section className="panel"><h2>{migration?'Démonstration avant / après':'Tester avant la migration'}</h2>
    <p>Les applications Tkinter s’ouvrent dans une fenêtre Windows sur ce poste. Chaque action crée sa propre copie et sa base SQLite. Fermez la fenêtre après le test. Délai maximal : 15 minutes.</p>
    {(query.error||launch.error)&&<p role="alert">{String(query.error||launch.error)}</p>}
    {query.isLoading&&<p>Vérification du profil de lancement…</p>}
    <div className="desktop-columns">{Object.entries(query.data?.sides||{}).map(([key,panel])=>{
      const side=key as Side;
      return <article key={side}><h3>{title[side]}</h3><p>{side==='original'?'Source':'Cible'} · Python {query.data?.recorded_id?(side==='original'?'2.7.18':'3.14.0'):(side==='original'?(migration?.state.source_version||'à déterminer'):'3')}</p>
        {panel.reason&&<p className="alert">{panel.reason}</p>}
        <div className="button-row">{(Object.keys(actions) as Action[]).map(action=><button type="button" className={'button '+(action==='app'?'primary':'secondary')} key={action}
          disabled={!panel.available||launch.isPending||panel.runs.some(r=>r.action===action&&['starting','running'].includes(r.status))}
          onClick={()=>confirmAction(side,action)}>{action==='app'?(side==='original'?'Lancer l’application originale':'Lancer l’application migrée'):actions[action]}</button>)}</div>
        <History runs={panel.runs} base={base+'/'+side}/>
      </article>;
    })}</div>
    {query.data?.recorded_id&&query.data.recorded_id!==migration?.id&&<p><Link to={'/migrations/'+query.data.recorded_id+'/demo'}>Voir la migration enregistrée de cette archive et ses preuves</Link></p>}
  </section>
  {migration&&<section className="panel"><h2>Migration en cours de consultation</h2><p>{migration.state.token_usage.toLocaleString('fr-FR')} tokens · {Math.round(migration.state.execution_time)} s actives · Verdict du pipeline : {migration.state.final_report?.verdict||'en attente'}</p>
    <div className="button-row"><Link to={'/migrations/'+migration.id+'/workspace'}>Décisions des quatre agents</Link><Link to={'/migrations/'+migration.id+'/plan'}>Plan et approbation</Link><Link to={'/migrations/'+migration.id+'/report'}>Rapport et export du pipeline</Link></div></section>}
  {query.data&&migration&&<LatestComparison data={query.data}/>}
  {query.data?.archive_error&&<p role="alert">{query.data.archive_error}</p>}
  {query.data?.archive&&<Archived proof={query.data.archive} base={base}/>}
  {migration&&<MigrationDiff migration={migration} compareCurrent/>}</>;
}
