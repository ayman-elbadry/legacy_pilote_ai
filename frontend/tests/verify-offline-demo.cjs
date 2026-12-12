const {chromium}=require('playwright');
const path=require('node:path');const fs=require('node:fs');const {pathToFileURL}=require('node:url');
(async()=>{const root=path.resolve(__dirname,'../..');const product=process.env.LEGACYPILOT_PROOF_LABEL==='semantics_product_audited';const browser=await chromium.launch();try{
 const context=await browser.newContext({offline:true});const page=await context.newPage();
 await page.goto(pathToFileURL(path.join(root,'deliverables/defense',product?'production-audit':'','demonstration-hors-ligne.html')).href);
 await page.waitForFunction(()=>{const video=document.querySelector('video');return Number.isFinite(video.duration)&&video.duration>10;});
 const state=await page.locator('video').evaluate(async video=>{await video.play();await new Promise(r=>setTimeout(r,1200));return {duration:video.duration,currentTime:video.currentTime,videoWidth:video.videoWidth,videoHeight:video.videoHeight,paused:video.paused};});
 if(state.paused||state.currentTime<=0||state.videoWidth!==1440)throw new Error('Offline video did not play');
 await page.screenshot({path:path.join(root,'runtime/offline-demo-playback.png')});
 fs.writeFileSync(path.join(root,product?'reports/offline-demo-product-validation.json':'reports/offline-demo-validation.json'),JSON.stringify({offline:true,real_browser_playback:state},null,2));
 console.log(JSON.stringify(state));await context.close();
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});
