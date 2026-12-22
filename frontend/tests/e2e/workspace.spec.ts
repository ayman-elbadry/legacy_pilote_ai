import { expect, test } from '@playwright/test';
import path from 'node:path';

test('dashboard, navigation and responsive interface',async({page})=>{
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Un nouveau chapitre pour votre code.'})).toBeVisible();
  await expect(page.getByText('Votre équipe de migration')).toBeVisible();
  await page.screenshot({path:'../deliverables/screenshots/platform-20261217/dashboard.png',fullPage:true});
  await page.getByRole('link',{name:'Nouvelle migration'}).first().click();
  await expect(page.getByRole('heading',{name:'Offrez une suite à votre projet.'})).toBeVisible();
  await page.getByRole('button',{name:'GitHub public'}).click();
  await expect(page.getByLabel('URL GitHub')).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Un nouveau chapitre pour votre code.'})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
  await page.screenshot({path:'../deliverables/screenshots/platform-20261217/dashboard-mobile.png',fullPage:true});
});

test('real ZIP import and queued migration',async({page})=>{
  test.setTimeout(45000);
  await page.goto('/new');
  await page.getByLabel('Archive ZIP').setInputFiles(path.resolve('../deliverables/fixtures/calculator.zip'));
  await page.getByRole('button',{name:'Importer et inspecter'}).click();
  await expect(page.getByRole('heading',{name:'Projet importé'})).toBeVisible();
  await page.getByRole('button',{name:'Démarrer l’analyse'}).click();
  await expect(page).toHaveURL(/\/migrations\/[a-f0-9-]+$/, {timeout: 20000});
  await expect(page.getByRole('heading',{name:'Votre espace de migration'})).toBeVisible();
  await page.getByRole('link',{name:'Analyse',exact:true}).click();
  await expect(page.getByRole('heading',{name:/Analyse en attente|Inventaire du projet/})).toBeVisible();
  await page.screenshot({path:'../deliverables/screenshots/platform-20261217/migration.png',fullPage:true});
});

test('Monaco displays a local Python diff without browser errors',async({page})=>{
  const errors:string[]=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto('/tests/editor-preview.html');
  await expect(page.locator('.monaco-diff-editor')).toBeVisible({timeout:20000});
  await expect(page.locator('.view-lines').first()).toContainText('return');
  expect(errors).toEqual([]);
});

test('trusted fixture selection and local runner limits are visible', async({page})=>{
  await page.goto('/new');
  await expect(page.getByText('Projet externe non fiable', {exact:false})).toBeVisible();
  await page.getByRole('button',{name:'Fixture approuvée'}).click();
  await expect(page.getByLabel('Fixture de confiance')).toHaveValue('semantics');
  await expect(page.getByRole('region',{name:'Configuration du runner'})).toBeVisible();
  await expect(page.getByText(/subprocess et venv/)).toBeVisible();
  await expect(page.getByText('2.7.18',{exact:true})).toBeVisible();
  await page.screenshot({path:'../deliverables/screenshots/platform-20261217/runner-local.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
});
