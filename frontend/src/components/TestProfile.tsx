import {useQuery} from '@tanstack/react-query';
import {api} from '../services/api';

type Profile={unittest_methods:number;methods:{category:string}[];files:{file:string;unittest_methods:number;requires_isolation:boolean;requires_interactive_session:boolean;findings:{line:number;operation:string}[]}[]};

export default function TestProfile({id}:{id:string}){
  const profile=useQuery({queryKey:['test-profile',id],queryFn:()=>api<Profile>(`/migrations/${id}/test-profile`)});
  if(profile.error)return <div role="alert">Inventaire des tests indisponible : {String(profile.error)}</div>;
  if(!profile.data)return <p>Classification statique des tests…</p>;
  const data=profile.data;
  return <section className="panel"><h2>Tests conservés et exigences d’exécution</h2><p>{data.unittest_methods} méthodes unittest détectées : {data.methods.filter(row=>row.category==='business_candidate_requires_review').length} candidates métier à revoir ; {data.methods.filter(row=>row.category==='integration_requires_isolation').length} nécessitant une isolation.</p><p>Aucun test exécuté par cet inventaire. Aucune autorisation ni exclusion automatique. Les opérations au niveau du module restent à examiner, même pour les méthodes métier.</p>{data.files.map(row=><details key={row.file}><summary>{row.file} · {row.unittest_methods} méthode(s){row.requires_isolation?' · isolation requise':''}{row.requires_interactive_session?' · session Windows interactive requise':''}</summary>{row.findings.map((finding,index)=><p key={index}>Ligne {finding.line} : {finding.operation}</p>)}</details>)}<p>Contrôles manuels : dialogues natifs, affichage, parcours utilisateur et comparaison métier après autorisation.</p></section>;
}
