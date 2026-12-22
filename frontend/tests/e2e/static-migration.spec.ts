import {test,expect} from '@playwright/test';

test('real static plan keeps execution trust separate and exposes preserved tests',async({page,request})=>{
  test.setTimeout(90000);
  const id=process.env.LEGACYPILOT_STATIC_ID||'82fa61da-3b6d-47da-978b-d3c82cec6ec8';
  const result=await request.get(`/api/v1/migrations/${id}`);
  test.skip(result.status()===404,'Actual static run absent; no invented provider run substituted');
  expect(result.ok()).toBeTruthy();
  const before=await result.json();
  expect(before.state.validation_mode).toBe('static');
  expect(before.state.fixture_authorization).toBeNull();
  expect(before.state.baseline_results).toBeNull();
  await page.goto(`/migrations/${id}/plan`);
  await expect(page.getByText('MODE STATIQUE — AUCUNE EXÉCUTION DU PROJET',{exact:true})).toBeVisible({timeout:30000});
  await expect(page.getByText(/54 méthodes unittest détectées/)).toBeVisible();
  await expect(page.getByText(/Aucune autorisation ni exclusion automatique/)).toBeVisible();
  await expect(page.getByRole('heading',{name:'Un plan incrémental, sous votre contrôle'})).toBeVisible();
  if(before.status==='awaiting_approval')await expect(page.getByRole('button',{name:'Approuver le plan',exact:true})).toBeDisabled();
  const after=await(await request.get(`/api/v1/migrations/${id}`)).json();
  expect(after.state.human_approval).toBe(before.state.human_approval);
  expect(after.state.token_usage).toBe(before.state.token_usage);
});
