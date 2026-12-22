import {useState} from 'react';
import {useMutation,useQuery,useQueryClient} from '@tanstack/react-query';
import {api,post} from '../services/api';
import type {Migration} from '../types';
import TokenBudgetChoice from './TokenBudgetChoice';
import type {BudgetChoice} from './TokenBudgetChoice';

type Budget={initial:number;limit:number;reported_consumed:number;accounted_consumed:number;remaining:number;next_call?:{required_for_next_call:number;input_token_upper_bound:number;minimum_output_tokens:number;estimation_method:string}|null};
const format=(n:number)=>n.toLocaleString('fr-FR');
export function errorGuidance(reason:NonNullable<Migration['state']['blocked_reason']>){
  if(reason.kind==='local_budget'||reason.kind==='BudgetExceeded'&&reason.message?.toLowerCase().includes('token budget'))return ['Budget local insuffisant','Augmenter le plafond de cette migration, puis reprendre. Les compteurs et checkpoints sont conservés.'];
  if(reason.kind==='quota')return [`Quota Groq ${reason.quota_category||'non précisé'}`,reason.quota_category==='TPD'||reason.quota_category==='RPD'?'Attendre le renouvellement quotidien et le délai annoncé. Un budget local plus élevé ne débloque pas ce quota.':'Attendre le délai fournisseur avant de reprendre. Réduire les appels (RPM) ou leur volume (TPM) ; ne pas multiplier les reprises.'];
  if(reason.kind==='context')return ['Contexte maximal du modèle dépassé','Réduire le contexte ou subdiviser la tâche. Augmenter le budget local ne change pas la fenêtre du modèle.'];
  if(reason.kind==='connection')return ['Erreur réseau','Vérifier la connexion au fournisseur, puis reprendre depuis le checkpoint.'];
  if(reason.kind==='format')return ['Réponse structurée invalide','Consulter les traces et le schéma attendu. Les reprises de format sont limitées et leurs tokens restent comptés.'];
  if(reason.kind==='execution_time_limit')return ['Durée maximale atteinte','Examiner la limite de durée côté serveur ; le plafond de tokens ne modifie pas cette limite.'];
  return ['Blocage technique','Consulter la cause et les journaux avant de reprendre. Les autorisations d’exécution restent distinctes.'];
}
export default function MigrationBudget({migration}:{migration:Migration}){
  const cache=useQueryClient();
  const budget=useQuery({queryKey:['token-budget',migration.id,migration.status,migration.state.token_usage,migration.state.approved_token_budget],queryFn:()=>api<Budget>(`/migrations/${migration.id}/budget`)});
  const [open,setOpen]=useState(false),[choice,setChoice]=useState<BudgetChoice>({value:100000,confirm_custom_budget:false,valid:true});
  const refresh=()=>{cache.invalidateQueries({queryKey:['migration',migration.id]});cache.invalidateQueries({queryKey:['token-budget',migration.id]});cache.invalidateQueries({queryKey:['events',migration.id]});setOpen(false);};
  const increase=useMutation({mutationFn:()=>post(`/migrations/${migration.id}/budget`,{token_budget:choice.value,confirm_custom_budget:choice.confirm_custom_budget}),onSuccess:refresh});
  const resume=useMutation({mutationFn:()=>post(`/migrations/${migration.id}/resume`),onSuccess:refresh});
  const data=budget.data,reason=migration.state.blocked_reason;
  if(!data||typeof data.limit!=='number')return budget.error?<p role="alert">Budget indisponible : {String(budget.error)}</p>:null;
  const editable=['created','blocked','paused','error','awaiting_approval','awaiting_code_review','incomplete','human_review_required'].includes(migration.status);
  const initialChoice=[100000,200000,500000,1000000].find(value=>value>data.limit)??1000000;
  const sufficient=data.remaining>=Math.max(256,data.next_call?.required_for_next_call||0);
  const quotaWait=reason?.retry_available_at?Date.parse(reason.retry_available_at)>Date.now():false;
  const guidance=reason?.kind?errorGuidance(reason):null;
  return <section className="panel" aria-label="Budget de tokens"><h2>Budget de cette migration</h2><p>Budget initial : <strong>{format(data.initial)}</strong> · Plafond actuel : <strong>{format(data.limit)}</strong></p><p>Tokens consommés (fournisseur) : <strong>{format(data.reported_consumed)}</strong> · Tokens restants (comptabilisés) : <strong>{format(data.remaining)}</strong></p>{data.accounted_consumed!==data.reported_consumed&&<p>Consommation comptabilisée avec réservations conservatrices : {format(data.accounted_consumed)}.</p>}<p>Estimation nécessaire pour le prochain appel : {data.next_call?`${format(data.next_call.required_for_next_call)} tokens, dont ${format(data.next_call.minimum_output_tokens)} minimum pour la réponse (borne prudente en octets UTF-8, pas une tokenisation exacte).`:'Pas encore enregistrée ; calculée avant tout prochain appel.'}</p>{reason?.message&&<div className="alert"><strong>{guidance?.[0]}</strong><p>{reason.message}</p><p>{guidance?.[1]}</p>{reason.retry_after!=null&&<p>Délai fournisseur annoncé : {reason.retry_after} seconde(s).</p>}</div>}{editable&&<button className="button secondary" onClick={()=>{setChoice({value:initialChoice,confirm_custom_budget:false,valid:initialChoice<1000000});setOpen(!open);}}>Augmenter le budget</button>}{open&&<><TokenBudgetChoice key={data.limit} initial={initialChoice} onChange={setChoice}/><button className="button primary" disabled={!choice.valid||choice.value<=data.limit||choice.value<data.accounted_consumed+(data.next_call?.required_for_next_call||0)||increase.isPending} onClick={()=>increase.mutate()}>Enregistrer le nouveau budget</button></>}{['blocked','paused','error','awaiting_code_review'].includes(migration.status)&&<button className="button primary" disabled={!sufficient||quotaWait||resume.isPending} onClick={()=>resume.mutate()}>Reprendre la migration</button>}{(increase.error||resume.error)&&<p role="alert">{String(increase.error||resume.error)}</p>}<p className="muted">Modifier ce plafond n’autorise aucun code, ne réinitialise aucune consommation et ne modifie aucun quota du fournisseur.</p></section>;
}
