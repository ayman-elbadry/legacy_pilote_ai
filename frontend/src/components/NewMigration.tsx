import {useState} from 'react';
import {useMutation,useQuery,useQueryClient} from '@tanstack/react-query';
import {useNavigate} from 'react-router-dom';
import {Upload,FolderGit2,ShieldCheck,Play,FileSearch} from 'lucide-react';
import {api,post} from '../services/api';
import type {Migration,Project,ProjectInventory,Settings} from '../types';
import RunnerInfo from './RunnerInfo';
import DesktopDemo from './DesktopDemo';
import FileTree from './FileTree';
import TokenBudgetChoice from './TokenBudgetChoice';
import type {BudgetChoice} from './TokenBudgetChoice';

const storedProject='legacypilot-import-project';
export default function NewMigration({settings}:{settings?:Settings}){
  const navigate=useNavigate(),cache=useQueryClient();
  const [mode,setMode]=useState<'zip'|'github'|'fixture'>('zip');
  const [file,setFile]=useState<File|null>(null),[fixture,setFixture]=useState('semantics');
  const [url,setUrl]=useState(''),[ref,setRef]=useState(''),[source,setSource]=useState('2.7');
  const [attempts,setAttempts]=useState(3),[name,setName]=useState('');
  const [validationMode,setValidationMode]=useState<'dynamic'|'static'>('dynamic');
  const [budget,setBudget]=useState<BudgetChoice>({value:30000,confirm_custom_budget:false,valid:true});
  const [objectives,setObjectives]=useState('Préserver toutes les fonctionnalités, les données et les attentes métier.');
  const [projectId,setProjectId]=useState(sessionStorage.getItem(storedProject)||'');
  const [selected,setSelected]=useState(''),[dragging,setDragging]=useState(false),[localError,setLocalError]=useState('');
  const catalog=useQuery({queryKey:['fixtures'],queryFn:()=>api<{items:{id:string;approved:boolean}[]}>('/fixtures')});
  const inventory=useQuery({queryKey:['project-inventory',projectId],queryFn:()=>api<ProjectInventory>(`/projects/${projectId}/inventory`),enabled:!!projectId});
  const code=useQuery({queryKey:['project-preview',projectId,selected],queryFn:()=>api<{source:string|null;binary:boolean}>(`/projects/${projectId}/source?file=${encodeURIComponent(selected)}`),enabled:!!projectId&&!!selected});
  function reset(){setProjectId('');setSelected('');sessionStorage.removeItem(storedProject);}
  function choose(value:File|null){reset();setLocalError('');if(value&&!value.name.toLowerCase().endsWith('.zip')){setLocalError('Veuillez sélectionner une archive ZIP.');setFile(null);return;}setFile(value);setName(value?.name.replace(/\.zip$/i,'')||'');}
  const upload=useMutation({mutationFn:async()=>{
    if(mode==='fixture')return post<Project>('/projects/import/fixture',{fixture_id:fixture});
    if(mode==='github')return post<Project>('/projects/import/github',{url,ref});
    if(!file)throw new Error('Sélectionnez une archive ZIP');
    const body=new FormData();body.append('file',file);return api<Project>('/projects/import/zip',{method:'POST',body});
  },onSuccess:project=>{setProjectId(project.id);setName(current=>current||project.name);sessionStorage.setItem(storedProject,project.id);cache.invalidateQueries({queryKey:['projects']});}});
  const start=useMutation({mutationFn:async()=>{
    const run=await post<Migration>('/migrations',{project_id:projectId,project_name:name||inventory.data?.name,source_version:source,target_version:'3',objectives,max_attempts:attempts,validation_mode:validationMode,token_budget:budget.value,confirm_custom_budget:budget.confirm_custom_budget});
    await post(`/migrations/${run.id}/start`);return run;
  },onSuccess:run=>{cache.invalidateQueries({queryKey:['migrations']});sessionStorage.removeItem(storedProject);navigate(`/migrations/${run.id}`);}});
  const error=localError||upload.error||start.error||inventory.error||catalog.error;
  return <><div className="page-title"><div><p className="eyebrow">NOUVELLE MIGRATION</p><h1>Offrez une suite à votre projet.</h1><p className="muted">L’archive et les empreintes originales sont conservées. Chaque migration utilise sa propre copie.</p></div></div>
  <div className="form-grid"><section className="panel import-form"><h2>1. Importer et examiner le projet</h2>
    <div className="segmented">{([['zip','Archive ZIP',Upload],['github','GitHub public',FolderGit2],['fixture','Fixture approuvée',ShieldCheck]] as const).map(([key,label,Icon])=><button type="button" key={key} className={mode===key?'selected':''} onClick={()=>{setMode(key);reset();}}><Icon size={16}/>{label}</button>)}</div>
    {mode==='zip'?<label className={`drop-zone ${dragging?'dragging':''}`} onDragOver={event=>{event.preventDefault();setDragging(true);}} onDragLeave={()=>setDragging(false)} onDrop={event=>{event.preventDefault();setDragging(false);choose(event.dataTransfer.files[0]||null);}}><div className="upload-circle"><Upload size={24}/></div><strong>{file?.name||'Glissez votre archive ZIP ici'}</strong><span>Ou cliquez pour choisir un fichier · maximum 20 Mo</span>{file&&<span>{(file.size/1024).toFixed(1)} Ko sélectionnés</span>}<input aria-label="Archive ZIP" type="file" accept=".zip" onChange={event=>choose(event.target.files?.[0]||null)}/></label>:mode==='github'?<><label>URL du dépôt public<input aria-label="URL GitHub" type="url" value={url} onChange={event=>{setUrl(event.target.value);reset();}} placeholder="https://github.com/organisation/projet"/></label><label>Commit ou tag (optionnel)<input value={ref} onChange={event=>{setRef(event.target.value);reset();}}/></label><p className="muted">Dépôt public uniquement. Le commit résolu est conservé ; aucune publication n’est effectuée.</p></>:<label>Fixture de confiance<select aria-label="Fixture de confiance" value={fixture} onChange={event=>{setFixture(event.target.value);reset();}}>{catalog.data?.items.filter(item=>item.approved).map(item=><option key={item.id}>{item.id}</option>)}</select></label>}
    {mode!=='fixture'&&<div className="alert">Projet externe non fiable : importation et analyse statique sans exécution. Une revue humaine des empreintes exactes est requise avant toute exécution locale.</div>}
    <button type="button" className="button secondary full" disabled={upload.isPending||(mode==='zip'&&!file)||(mode==='github'&&!url)} onClick={()=>upload.mutate()}><FileSearch size={16}/>{upload.isPending?'Import et inventaire…':'Importer et inspecter'}</button>
    <h2 className="import-second-step">2. Configurer la migration</h2>
    <label>Mode de migration<select aria-label="Mode de migration" value={validationMode} onChange={event=>setValidationMode(event.target.value as 'dynamic'|'static')}><option value="static">Migration statique — candidat Python 3 non validé</option><option value="dynamic">Migration avec validation dynamique — autorisations requises</option></select></label>
    <div className="alert">{validationMode==='static'?'Les quatre agents peuvent analyser et transformer une copie sans importer ni exécuter le projet. Aucun test ni baseline ne sera lancé. Le résultat sera un candidat UNVALIDATED ; le plan reste à approuver.':'La baseline Python 2 et les tests Python 3 nécessitent un runner approprié et la revue des versions exactes. Un projet non autorisé reste bloqué ; vous pourrez créer une migration statique liée.'}</div>
    <TokenBudgetChoice onChange={setBudget}/>
    <label>Nom du projet<input value={name} onChange={event=>setName(event.target.value)} maxLength={200}/></label>
    <div className="form-row"><label>Version source<select value={source} onChange={event=>setSource(event.target.value)}><option value="2.7">Python 2.7</option><option value="3">Python 3</option></select></label><label>Version cible<select aria-label="Version cible" value="3" disabled><option value="3">Python 3</option></select></label></div>
    <label>Objectifs de migration<textarea rows={3} value={objectives} maxLength={2000} onChange={event=>setObjectives(event.target.value)}/></label>
    <label>Tentatives maximales par tâche<select value={attempts} onChange={event=>setAttempts(Number(event.target.value))}>{[1,2,3,4,5].map(value=><option key={value}>{value}</option>)}</select></label>
    <p className="muted">L’approbation du plan et l’autorisation d’exécuter le code sont deux étapes distinctes.</p>
    {error&&<div role="alert" className="alert danger">{error instanceof Error?error.message:String(error)}</div>}
    <button className="button primary full" disabled={!inventory.data||!budget.valid||start.isPending} onClick={()=>start.mutate()}><Play size={16}/>{start.isPending?'Création du job…':'Démarrer l’analyse'}</button>
  </section><div><RunnerInfo settings={settings}/>{inventory.data?<section className="panel"><h2>Projet importé</h2><dl className="project-facts"><dt>Projet</dt><dd>{inventory.data.name}</dd><dt>Fichiers</dt><dd>{inventory.data.file_count} dont {inventory.data.python_files} Python</dd><dt>Archive</dt><dd>{inventory.data.archive_bytes===null?'Import distant / fixture':`${(inventory.data.archive_bytes/1024).toFixed(1)} Ko`}</dd><dt>Langage détecté</dt><dd>{inventory.data.language}</dd><dt>Version source (indices statiques)</dt><dd>{inventory.data.source_version==='not_inferred'?'Indéterminée':inventory.data.source_version}</dd><dt>Points d’entrée détectés</dt><dd>{inventory.data.entry_points?.join(', ')||'Aucun point identifié'}</dd><dt>Dépendances déclarées</dt><dd>{inventory.data.declared_dependencies?.join(', ')||'Aucun paquet détecté dans requirements.txt'}</dd><dt>Modules importés (inspection textuelle)</dt><dd>{inventory.data.import_roots?.join(', ')||'Aucun import identifié'}</dd><dt>Original</dt><dd>{inventory.data.original_integrity.status==='verified'?'Empreintes vérifiées':'Référence historique sans manifeste'}</dd><dt>Exécution locale</dt><dd>{inventory.data.trust_status==='authorized'?'Version autorisée à revérifier':'Revue du code requise'}</dd></dl><FileTree files={inventory.data.files.map(item=>item.path)} selected={selected} onSelect={setSelected}/></section>:<section className="panel subtle-panel"><h3>Un import vérifiable</h3><p className="muted">Importez d’abord le projet pour afficher sa taille réelle, son arborescence, ses empreintes et son code avant de démarrer.</p></section>}</div></div>
  {inventory.data&&<DesktopDemo projectId={projectId}/>}
  {selected&&<section className="panel"><h2>Source originale — {selected}</h2>{code.error?<div role="alert">{String(code.error)}</div>:code.data?.binary?<p>Ressource binaire conservée. Consultez-la dans l’archive originale.</p>:<pre>{code.data?.source??'Chargement…'}</pre>}</section>}</>;
}
