// UI unit contracts: provider results are not simulated as production evidence.
import {fireEvent,render,screen,waitFor} from '@testing-library/react';
import {describe,it,expect,vi,afterEach} from 'vitest';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import TokenBudgetChoice from '../src/components/TokenBudgetChoice';
import MigrationBudget,{errorGuidance} from '../src/components/MigrationBudget';
import type {Migration} from '../src/types';

afterEach(()=>vi.unstubAllGlobals());
describe('Per migration token budgets',()=>{
 it('requires a valid integer and explicit custom confirmation, reset when edited',()=>{
  const change=vi.fn();render(<TokenBudgetChoice onChange={change}/>);
  fireEvent.change(screen.getByLabelText('Budget maximal de tokens'),{target:{value:'custom'}});
  fireEvent.change(screen.getByLabelText('Nombre personnalisé de tokens'),{target:{value:'999'}});
  expect(change.mock.lastCall?.[0].valid).toBe(false);
  fireEvent.change(screen.getByLabelText('Nombre personnalisé de tokens'),{target:{value:'75000'}});
  expect(change.mock.lastCall?.[0].valid).toBe(false);
  fireEvent.click(screen.getByRole('checkbox'));
  expect(change.mock.lastCall?.[0]).toEqual({value:75000,valid:true,confirm_custom_budget:true});
  fireEvent.change(screen.getByLabelText('Nombre personnalisé de tokens'),{target:{value:'76000'}});
  expect(change.mock.lastCall?.[0].valid).toBe(false);
  expect(screen.getByRole('checkbox')).not.toBeChecked();
 });
 it('blocks an insufficient resume, saves a scoped budget, then enables resume',async()=>{
  let limit=30000;const writes:{url:string;body:unknown}[]=[];
  const fetch=vi.fn(async(input:string,options?:RequestInit)=>({ok:true,json:async()=>{
   if(options?.method==='POST'){
    writes.push({url:input,body:options.body?JSON.parse(String(options.body)):null});
    if(input.endsWith('/budget'))limit=100000;
    return {};
   }
   return {initial:30000,limit,reported_consumed:21519,accounted_consumed:21519,remaining:limit-21519,next_call:{required_for_next_call:14535,minimum_output_tokens:256}};
  }}));
  vi.stubGlobal('fetch',fetch);
  const migration={id:'budget-unit',status:'blocked',state:{token_usage:21519,blocked_reason:{kind:'local_budget',message:'Token budget insufficient for next structured call'}}} as Migration;
  render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><MigrationBudget migration={migration}/></QueryClientProvider>);
  await screen.findByText('Budget de cette migration');
  expect(screen.getByRole('button',{name:'Reprendre la migration'})).toBeDisabled();
  fireEvent.click(screen.getByRole('button',{name:'Augmenter le budget'}));
  fireEvent.click(screen.getByRole('button',{name:'Enregistrer le nouveau budget'}));
  await waitFor(()=>expect(screen.getByRole('button',{name:'Reprendre la migration'})).toBeEnabled());
  fireEvent.click(screen.getByRole('button',{name:'Reprendre la migration'}));
  await waitFor(()=>expect(writes).toHaveLength(2));
  expect(writes[0]).toEqual({url:'/api/v1/migrations/budget-unit/budget',body:{token_budget:100000,confirm_custom_budget:false}});
  expect(writes[1].url).toBe('/api/v1/migrations/budget-unit/resume');
  expect(writes.some(row=>JSON.stringify(row.body).includes('token_usage'))).toBe(false);
 });
 it.each([
  [{kind:'local_budget'},'Budget local insuffisant'],
  [{kind:'quota',quota_category:'RPM'},'Quota Groq RPM'],
  [{kind:'quota',quota_category:'TPM'},'Quota Groq TPM'],
  [{kind:'quota',quota_category:'TPD'},'Quota Groq TPD'],
  [{kind:'context'},'Contexte maximal du modèle dépassé'],
  [{kind:'connection'},'Erreur réseau'],
  [{kind:'format'},'Réponse structurée invalide'],
 ])('explains %s with its own remedy',(reason,label)=>{expect(errorGuidance(reason)[0]).toBe(label);});
});
