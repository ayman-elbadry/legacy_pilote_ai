import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {api,download} from '../services/api';
import type {Migration} from '../types';

export default function ArtifactDownloads({migration}:{migration:Migration}){
  const [error,setError]=useState('');
  const report=useQuery({queryKey:['report-summary',migration.id,migration.status],queryFn:()=>api<{files_analyzed:number;files_modified:number;tasks_successful:number;tasks_failed:number;original_integrity:{status:string};test_categories:Record<string,string>}>(`/migrations/${migration.id}/report`)});
  const active=['created','queued','running','analyzing','pause_requested','cancel_requested'].includes(migration.status);
  async function save(kind:string){try{await download(kind==='original'?`/projects/${migration.project_id}/download`:`/migrations/${migration.id}/artifacts/${kind}`,`migration-${kind}.${kind==='diff'?'patch':kind==='original'?'zip':'json'}`);}catch(cause){setError(String(cause));}}
  return <details className="panel artifact-downloads"><summary>Résultats, intégrité et preuves téléchargeables</summary>{report.data&&<><p className="muted">{report.data.files_analyzed} fichiers Python analysés · {report.data.files_modified} modifiés · {report.data.tasks_successful} tâches traitées · {report.data.tasks_failed} échouées</p><p>Intégrité de l’original : <strong>{report.data.original_integrity.status}</strong></p></>}<p className="muted">La suite unittest contient les contrôles fournis par le projet. Les tests graphiques et la recette manuelle ne sont pas exécutés automatiquement et restent à valider séparément.</p><div className="button-row">{[['original','Projet original ZIP'],['tests','Résultats des tests JSON'],['traces','Traces des agents JSON'],['diff','Diff Git']].map(([key,label])=><button className="button secondary" key={key} disabled={key==='diff'&&active} onClick={()=>save(key)}>{label}</button>)}</div>{(error||report.error)&&<div role="alert">{error||String(report.error)}</div>}</details>;
}
