import {expect, test} from '@playwright/test';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const recorded='a365e4dc-cf83-4287-bb10-aba200052337';
const output=path.resolve('../runtime/desktop-demo/acceptance');

test('desktop comparison shows the real archived before/after and exports its verified bytes',async({page,request})=>{
  const available=await request.get('/api/v1/migrations/'+recorded+'/desktop-demo');
  test.skip(available.status()===404,'Recorded migration unavailable in this workspace');
  expect(available.ok()).toBeTruthy();
  await page.goto('/migrations/'+recorded+'/demo');
  const section=page.locator('section').filter({has:page.getByRole('heading',{name:'Recette externe enregistrée'})});
  await expect(section).toBeVisible({timeout:30000});
  await expect(section.getByText('54/54',{exact:true})).toHaveCount(2);
  await expect(section.getByText('24/24',{exact:true})).toHaveCount(2);
  await section.getByRole('combobox').selectOption('4');
  await expect.poll(()=>section.locator('img').evaluateAll(images=>images.filter(img=>(img as HTMLImageElement).naturalWidth>100).length)).toBe(2);
  fs.mkdirSync(output,{recursive:true});
  await section.screenshot({path:path.join(output,'comparaison-factures.png')});
  const event=page.waitForEvent('download');
  await section.getByRole('button',{name:'Télécharger le ZIP validé en externe'}).click();
  const file=await event;
  const archive=path.join(output,file.suggestedFilename());
  await file.saveAs(archive);
  expect(createHash('sha256').update(fs.readFileSync(archive)).digest('hex')).toBe('8160c38b90f24bc51066ceb5306a4300d99cc55684691719acee42ae82e23ee6');
});

test('operator-approved desktop buttons open both owned native windows',async({page,request})=>{
  test.skip(process.env.LEGACYPILOT_DEMO_DESKTOP!=='1','A local operator must explicitly opt in to host GUI execution');
  test.setTimeout(180000);
  const session=JSON.parse(fs.readFileSync(path.join(output,'session.json'),'utf-8'));
  const proofs=[];
  for(const side of ['original','migrated']){
    const base=side==='original'?'/projects/'+session.project:'/migrations/'+recorded;
    if(side==='original'){
      await page.goto('/new');
      await page.evaluate(id=>sessionStorage.setItem('legacypilot-import-project',id),session.project);
      await page.reload();
      await expect(page.locator('.project-facts dd').filter({hasText:/^2\.7\.18$/})).toBeVisible();
    }else await page.goto('/migrations/'+recorded+'/demo');
    const button=page.getByRole('button',{name:side==='original'?'Lancer l’application originale':'Lancer l’application migrée'});
    page.once('dialog',d=>d.dismiss());
    await button.click();
    page.once('dialog',d=>d.accept());
    const launched=page.waitForResponse(r=>r.url().endsWith(base+'/desktop-demo')&&r.request().method()==='POST');
    await button.click();
    const response=await launched;
    expect(response.status()).toBe(202);
    const id=(await response.json()).id;
    const current=async()=>{
      const view=await (await request.get('/api/v1'+base+'/desktop-demo')).json();
      return view.sides[side].runs.find((r:{id:string})=>r.id===id);
    };
    await expect.poll(async()=>(await current()).status,{timeout:30000}).toBe('running');
    const pid=Number((await current()).pid);
    expect(Number.isSafeInteger(pid)&&pid>0).toBeTruthy();
    // Only this launch's PID, exact session path and LegacyStock window may be closed.
    const script=`$p=Get-Process -Id ${pid} -ErrorAction Stop
      $cmd=(Get-CimInstance Win32_Process -Filter 'ProcessId=${pid}').CommandLine
      if ($cmd -notlike '*${id}*' -or $p.MainWindowTitle -ne 'LegacyStock - Gestion commerciale') {exit 1}
      if ($p.MainWindowHandle -eq 0) {exit 1}
      if (!$p.CloseMainWindow()) {exit 1}
      $p.MainWindowTitle`;
    await expect.poll(()=>{
      try {execFileSync('powershell.exe',['-NoProfile','-NonInteractive','-Command',script],{windowsHide:true,stdio:'ignore'});return true;}
      catch{return false;}
    },{timeout:60000,intervals:[1000,2000]}).toBe(true);
    await expect.poll(async()=>(await current()).status,{timeout:30000}).toBe('finished');
    proofs.push({side,scope:base,window:'LegacyStock - Gestion commerciale',...(await current())});
  }
  fs.writeFileSync(path.join(output,'native-windows.json'),JSON.stringify(proofs,null,2));
});
