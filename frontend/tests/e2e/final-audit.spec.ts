import {test,expect} from '@playwright/test';

test('recorded real semantics: every tab, source, evidence and downloads',async({page,request})=>{
 test.setTimeout(90000);
 const id=process.env.LEGACYPILOT_EVIDENCE_ID||'342c4add-9690-4de0-a105-0d0e12ee8885';
 const saved=await request.get(`/api/v1/migrations/${id}`);
 test.skip(saved.status()===404,'Historical real migration not present in a fresh installation; no invented run substituted');
 expect(saved.ok()).toBeTruthy();
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 for(const tab of ['workspace','analysis','plan','diff','tests','report']){
  await page.goto(`/migrations/${id}/${tab}`);
  await expect(page.getByRole('heading',{name:'Votre espace de migration'})).toBeVisible();
  if(tab==='analysis'){
   await page.getByRole('button',{name:'semantics.py',exact:true}).click();
   await expect(page.getByText('def split_bill',{exact:false}).first()).toBeVisible();
  }
  if(tab==='diff')await expect(page.locator('.monaco-diff-editor')).toBeVisible({timeout:30000});
  if(tab==='tests')await expect(page.getByRole('heading',{name:'Validation globale'})).toBeVisible();
  await page.screenshot({path:`../deliverables/screenshots/platform-20261217/audit-${tab}.png`,fullPage:true});
 }
 for(const [name,extension] of [['Rapport JSON','.json'],['Rapport PDF','.pdf'],['Projet et preuves ZIP','.zip']]){
  const pending=page.waitForEvent('download');
  await page.getByRole('button',{name,exact:true}).click();
  const download=await pending;
  expect(download.suggestedFilename()).toContain(extension);
  expect(await download.failure()).toBeNull();
 }
 expect(errors).toEqual([]);
});

test('Research Lab shows actual campaign denominators and unexecuted trials',async({page})=>{
 await page.goto('/research');
 await expect(page.getByRole('heading',{name:'Résultats scientifiques enregistrés'})).toBeVisible();
 await expect(page.getByText(/observations \/ 75 prévues/)).toBeVisible();
 await expect(page.getByText(/non exécutées, exclues des taux/).first()).toBeVisible();
 await page.screenshot({path:'../deliverables/screenshots/platform-20261217/audit-research.png',fullPage:true});
});

test('unknown ZIP inventory is readable but execution requires human review',async({page})=>{
 await page.goto('/new');
 await page.getByLabel('Archive ZIP').setInputFiles('../deliverables/fixtures/calculator.zip');
 await page.getByRole('button',{name:'Importer et inspecter'}).click();
 await expect(page.getByRole('heading',{name:'Projet importé'})).toBeVisible();
 await page.getByRole('button',{name:'Démarrer l’analyse'}).click();
 await expect(page.getByRole('heading',{name:'Revue développeur du code'})).toBeVisible({timeout:25000});
 await page.getByRole('link',{name:'Analyse',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Inventaire du projet'})).toBeVisible();
 await page.screenshot({path:'../deliverables/screenshots/platform-20261217/audit-zip-review.png',fullPage:true});
});
