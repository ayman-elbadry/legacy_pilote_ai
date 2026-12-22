import {lazy,Suspense,useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {api} from '../services/api';
import type {Migration} from '../types';
import FileTree from './FileTree';

const Editor=lazy(()=>import('./CodeDiff'));
type Files={original:string[];current:string[];modified:string[]};
export default function MigrationDiff({migration,compareCurrent=false}:{migration:Migration;compareCurrent?:boolean}){
  const changes=migration.state.code_changes||[];
  const [selected,setSelected]=useState(changes[0]?.file||''),[revision,setRevision]=useState(changes.length&&!compareCurrent?'0':'current');
  const files=useQuery({queryKey:['workspace-files',migration.id,migration.state.iteration_count],queryFn:()=>api<Files>(`/migrations/${migration.id}/files`)});
  const pair=useQuery({queryKey:['workspace-pair',migration.id,selected,migration.state.iteration_count,migration.status],queryFn:()=>api<{original:string|null;current:string|null;binary?:boolean}>(`/migrations/${migration.id}/file?file=${encodeURIComponent(selected)}`),enabled:!!selected});
  const currentChange=revision==='current'?undefined:changes[Number(revision)];
  const original=currentChange?.old??pair.data?.original??'',modified=currentChange?.new??pair.data?.current??'';
  const added=currentChange?.diff.split('\n').filter(line=>line.startsWith('+')&&!line.startsWith('+++')).length;
  const removed=currentChange?.diff.split('\n').filter(line=>line.startsWith('-')&&!line.startsWith('---')).length;
  function select(file:string){setSelected(file);setRevision('current');}
  const error=files.error||pair.error;
  return <section className="panel"><div className="panel-heading"><h2>Avant / après</h2><span className="muted">{files.data?.modified.length??0} fichier(s) modifié(s)</span></div>
    {error&&<div role="alert" className="alert danger">{String(error)}</div>}
    <div className="diff-workspace"><aside><h3>Original conservé</h3><FileTree files={files.data?.original||[]} selected={selected} onSelect={select} label="Arborescence originale"/><h3>Copie de migration</h3><FileTree files={files.data?.current||[]} selected={selected} onSelect={select} label="Arborescence modernisée"/></aside><div className="diff-code">
    <label>Fichier et tentative<select aria-label="Fichier et tentative" value={revision} onChange={event=>{setRevision(event.target.value);if(event.target.value!=='current')setSelected(changes[Number(event.target.value)].file);}}><option value="current">État actuel — {selected||'sélectionner un fichier'}</option>{changes.map((change,index)=><option key={index} value={index}>{change.file} · {change.task} · tentative {change.attempt}</option>)}</select></label>
    {currentChange&&<div className="alert">Tâche {currentChange.task} · Agent {currentChange.agent||'code_transformer'} · Tentative {currentChange.attempt} · +{added} / −{removed} lignes. {currentChange.rolled_back?'Cette tentative a été annulée par rollback.':'Consulter la vérification associée dans les traces.'}{currentChange.explanation&&<p>{currentChange.explanation}</p>}{currentChange.verification&&<p>Vérification : {currentChange.verification.verdict} — {currentChange.verification.reason}</p>}</div>}
    {selected?<>{pair.data?.binary?<p>Ressource binaire conservée ; comparaison textuelle indisponible.</p>:<Suspense fallback={<p>Chargement de Monaco…</p>}><Editor original={original} modified={modified}/></Suspense>}</>:<p className="muted">Sélectionnez un fichier de l’arborescence, ou une tentative historique.</p>}
    </div></div></section>;
}
