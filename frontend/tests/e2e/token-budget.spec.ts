import {test,expect} from '@playwright/test';
import path from 'node:path';

test('real import selects a budget, validates custom input and persists an independent increase',async({page,request})=>{
 test.setTimeout(90000);
 await page.goto('/new');
 await page.getByLabel('Archive ZIP').setInputFiles(path.resolve('../deliverables/fixtures/calculator.zip'));
 await page.getByRole('button',{name:'Importer et inspecter',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Projet importé'})).toBeVisible({timeout:30000});
 await page.getByLabel('Budget maximal de tokens').selectOption('custom');
 await page.getByLabel('Nombre personnalisé de tokens').fill('1000001');
 await expect(page.getByRole('button',{name:'Démarrer l’analyse',exact:true})).toBeDisabled();
 await page.getByLabel('Nombre personnalisé de tokens').fill('75000');
 await expect(page.getByRole('button',{name:'Démarrer l’analyse',exact:true})).toBeDisabled();
 await page.getByLabel('Je confirme ce budget personnalisé pour cette migration.').check();
 await expect(page.getByRole('button',{name:'Démarrer l’analyse',exact:true})).toBeEnabled();
 await page.getByLabel('Budget maximal de tokens').selectOption('200000');
 const creation=page.waitForResponse(r=>r.url().endsWith('/api/v1/migrations')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'Démarrer l’analyse',exact:true}).click();
 const created=await(await creation).json();
 expect(created.state.token_budget).toBe(200000);
 expect(created.state.initial_token_budget).toBe(200000);
 const id=created.id;
 await expect(page.getByRole('heading',{name:'Revue développeur du code'})).toBeVisible({timeout:30000});
 const panel=page.getByRole('region',{name:'Budget de tokens'});
 await panel.getByRole('button',{name:'Augmenter le budget',exact:true}).click();
 await panel.getByLabel('Budget maximal de tokens').selectOption('500000');
 const updated=page.waitForResponse(r=>r.url().endsWith('/budget')&&r.request().method()==='POST');
 await panel.getByRole('button',{name:'Enregistrer le nouveau budget',exact:true}).click();
 expect((await updated).ok()).toBeTruthy();
 await page.reload();
 await expect(panel.getByText('500 000',{exact:true}).first()).toBeVisible();
 const actual=await(await request.get(`/api/v1/migrations/${id}`)).json();
 expect(actual.state.approved_token_budget).toBe(500000);
 expect(actual.state.initial_token_budget).toBe(200000);
 expect(actual.state.token_usage).toBe(0);
 expect(actual.state.fixture_authorization).toBeNull();
 const resumed=page.waitForResponse(r=>r.url().endsWith('/resume')&&r.request().method()==='POST');
 await panel.getByRole('button',{name:'Reprendre la migration',exact:true}).click();
 expect((await resumed).status()).toBe(409); // Budget approval never grants execution trust.
 const events=await(await request.get(`/api/v1/migrations/${id}/events`)).json();
 expect(events.filter((row:{kind:string})=>row.kind==='llm'||row.kind==='request')).toEqual([]);
 await page.screenshot({path:'../runtime/budget-fix-20261217/03-new-project-budget-security.png',fullPage:true});
});

test('real resumed migration preserves consumed tokens and the static execution boundary',async({page,request})=>{
 const id='a365e4dc-cf83-4287-bb10-aba200052337';
 const response=await request.get(`/api/v1/migrations/${id}`);
 test.skip(response.status()===404,'Actual resumed migration absent; no invented Groq result substituted');
 const run=await response.json();
 expect(run.state.token_usage).toBeGreaterThanOrEqual(21519);
 expect(run.state.initial_token_budget).toBe(30000);
 // This long-lived evidence run may receive later explicit operator increases.
 const currentBudget=await(await request.get(`/api/v1/migrations/${id}/budget`)).json();
 expect(run.state.approved_token_budget).toBe(currentBudget.limit);
 expect(currentBudget.limit).toBeGreaterThanOrEqual(100000);
 expect(currentBudget.limit).toBeLessThanOrEqual(1000000);
 expect(run.state.validation_mode).toBe('static');
 expect(run.state.fixture_authorization).toBeNull();
 expect(run.state.baseline_results).toBeNull();
 await page.goto(`/migrations/${id}/report`);
 await expect(page.getByRole('region',{name:'Budget de tokens'})).toBeVisible({timeout:30000});
 await expect(page.getByText('MODE STATIQUE — AUCUNE EXÉCUTION DU PROJET',{exact:true})).toBeVisible();
 await page.screenshot({path:'../runtime/budget-fix-20261217/04-real-resumed-status.png',fullPage:true});
});
