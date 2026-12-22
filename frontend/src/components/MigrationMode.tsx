import {useMutation} from '@tanstack/react-query';
import {useNavigate} from 'react-router-dom';
import {post} from '../services/api';
import type {Migration} from '../types';
import TestProfile from './TestProfile';

export default function MigrationMode({migration}:{migration:Migration}){
  const navigate=useNavigate();
  const action=useMutation({mutationFn:()=>post<Migration>(`/migrations/${migration.id}/fork-static`),onSuccess:run=>navigate(`/migrations/${run.id}`)});
  if(migration.state.validation_mode==='static')return <><div className="alert"><strong>MODE STATIQUE — AUCUNE EXÉCUTION DU PROJET</strong><p>Analyse, transformation et revue du code avec les agents. Aucune baseline, aucun test dynamique ni import du projet. Le résultat est un candidat Python 3 fonctionnellement non validé. La confiance d’exécution reste inchangée.</p></div><TestProfile id={migration.id}/></>;
  return <section className="panel"><h2>Validation dynamique</h2><p>La baseline et les tests exigent les autorisations d’exécution. Une transformation statique peut continuer sans ces droits dans une nouvelle copie liée au même original.</p>{['awaiting_code_review','blocked','paused','error','incomplete','human_review_required','created'].includes(migration.status)&&<button className="button primary" disabled={action.isPending} onClick={()=>action.mutate()}>{action.isPending?'Création de la copie statique…':'Continuer avec une migration statique'}</button>}{action.error&&<div role="alert">{String(action.error)}</div>}</section>;
}
