import {useState} from 'react';

export type BudgetChoice={value:number;confirm_custom_budget:boolean;valid:boolean};
const presets=[['30000','Petit projet : 30 000'],['100000','Projet moyen : 100 000'],['200000','Projet complexe : 200 000'],['500000','Grand projet : 500 000']];
export default function TokenBudgetChoice({initial=30000,onChange}:{initial?:number;onChange:(value:BudgetChoice)=>void}){
  const [choice,setChoice]=useState(presets.some(([key])=>Number(key)===initial)?String(initial):'custom');
  const [custom,setCustom]=useState(String(initial)),[confirmed,setConfirmed]=useState(false);
  const amount=Number(choice==='custom'?custom:choice);
  const numberValid=Number.isSafeInteger(amount)&&amount>=1000&&amount<=1000000;
  function update(nextChoice:string,nextCustom:string,nextConfirmed:boolean){
    const value=Number(nextChoice==='custom'?nextCustom:nextChoice);
    onChange({value,confirm_custom_budget:nextChoice==='custom'&&nextConfirmed,valid:Number.isSafeInteger(value)&&value>=1000&&value<=1000000&&(nextChoice!=='custom'||nextConfirmed)});
  }
  return <div><label>Budget maximal de tokens<select aria-label="Budget maximal de tokens" value={choice} onChange={event=>{setChoice(event.target.value);setConfirmed(false);update(event.target.value,custom,false);}}>{presets.map(([value,label])=><option key={value} value={value}>{label}</option>)}<option value="custom">Budget personnalisé</option></select></label>{choice==='custom'&&<><label>Nombre personnalisé de tokens<input aria-label="Nombre personnalisé de tokens" type="number" min={1000} max={1000000} step={1} value={custom} onChange={event=>{setCustom(event.target.value);setConfirmed(false);update(choice,event.target.value,false);}}/></label>{!numberValid&&<p role="alert">Saisir un nombre entier entre 1 000 et 1 000 000.</p>}<label className="checkbox"><input type="checkbox" checked={confirmed} onChange={event=>{setConfirmed(event.target.checked);update(choice,custom,event.target.checked);}}/>Je confirme ce budget personnalisé pour cette migration.</label></>}<p className="muted">Plafond local cumulé, conservé à la reprise. Il ne garantit ni la disponibilité ni les quotas Groq et ne les contourne pas.</p></div>;
}
