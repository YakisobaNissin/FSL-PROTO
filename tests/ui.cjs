const { chromium } = require('playwright');
const fs = require('fs');
const assert = require('assert/strict');
(async () => {
 const browser = await chromium.launch({channel:'msedge', headless:true});
 const page = await browser.newPage({viewport:{width:1366,height:900}});
 const errors=[]; page.on('pageerror',e=>errors.push(e.message));
 let s={camera:'off',mode:'letters',mirror:false,sign_count:20,detecting:false,event_id:0,events:[],phase:'ready',label:null,confidence:null,generation:1,worker_busy:false,message:'',remaining:null,prepare_seconds:2,record_seconds:4};
 let streams=0, accepts=0;
 await page.route('http://fsl.test/**', async route=>{
  const u=new URL(route.request().url());
  if(u.pathname==='/') return route.fulfill({contentType:'text/html',body:fs.readFileSync('templates/combined.html','utf8').replace(/\{\{ url_for\('static', filename='([^']+)'\) \}\}/g, '/static/$1')});
  if(u.pathname.startsWith('/static/')) return route.fulfill({contentType:u.pathname.endsWith('.css')?'text/css':'text/javascript',body:fs.readFileSync('.'+u.pathname)});
  if(u.pathname==='/video_feed'){ streams++; s.camera='live'; return route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480"><rect width="640" height="480" fill="#334155"/></svg>'}); }
  if(u.pathname==='/api/state') return route.fulfill({json:s});
  const action=u.pathname.split('/').at(-1), p=route.request().postDataJSON();
  if(action==='mode'){s.mode=p.mode;s.phase='ready';s.label=null;s.detecting=false;s.generation++;}
  if(action==='detection')s.detecting=p.enabled;
  if(action==='mirror')s.mirror=!s.mirror;
  if(action==='record'){s.phase='countdown';s.remaining=2;}
  if(action==='cancel'){s.phase='ready';s.label=null;}
  if(action==='stop'){s.camera='off';s.detecting=false;}
  if(action==='accept'){accepts++;s.event_id++;s.events.push({id:s.event_id,mode:'signs',label:s.label});s.phase='ready';s.label=null;}
  return route.fulfill({json:s});
 });
 await page.goto('http://fsl.test/');
 await page.waitForTimeout(350); assert.equal(streams,0);
 await page.click('#read-guide'); assert.equal(await page.evaluate(()=>document.activeElement.id),'guide-title');
 await page.click('#guide-back'); await page.click('#read-guide'); await page.click('#open-workspace');
 await page.waitForTimeout(350); assert.equal(streams,0);
 await page.click('#camera-toggle'); await page.waitForTimeout(400); assert.equal(streams,1);
 await page.click('#detection-toggle'); await page.waitForTimeout(100); assert(s.detecting);
 s.event_id++;s.events.push({id:s.event_id,mode:'letters',label:'A'});
 await page.locator('#workspace-title').focus(); await page.keyboard.press('Space'); await page.waitForTimeout(350);
 assert.equal(await page.inputValue('#draft'),'A ');
 await page.keyboard.press('Backspace'); await page.waitForTimeout(300);assert.equal(await page.inputValue('#draft'),'A');
 await page.locator('#draft').fill('Typing'); await page.keyboard.press('End'); await page.keyboard.type(' space');assert.equal(await page.inputValue('#draft'),'Typing space');
 await page.click('#help'); assert(await page.locator('#help-dialog').evaluate(e=>e.open));assert(!s.detecting);
 await page.keyboard.press('Escape');assert.equal(await page.evaluate(()=>document.activeElement.id),'help');
 await page.click('#mirror'); assert(s.mirror);
 await page.click('[data-mode="signs"]');await page.click('#record');await page.waitForTimeout(100);assert.equal(s.phase,'countdown');
 assert(await page.locator('#record-progress').isVisible());
 await page.locator('#workspace-title').focus();await page.keyboard.press('Escape');await page.waitForTimeout(150);assert.equal(s.phase,'ready');
 await page.click('#record');await page.waitForTimeout(100);await page.click('#cancel');await page.waitForTimeout(100);
 s.phase='result';s.label='HELLO';s.confidence=1.25;await page.waitForTimeout(400);
 await page.locator('#workspace-title').focus();await page.keyboard.press('Enter');await page.waitForTimeout(400);assert.equal(accepts,1);assert((await page.inputValue('#draft')).endsWith(' HELLO'));
 await page.keyboard.press('Enter');await page.waitForTimeout(100);assert.equal(accepts,1);
 await page.uncheck('#shortcuts');await page.locator('#workspace-title').focus();const old=await page.inputValue('#draft');await page.keyboard.press('Space');assert.equal(await page.inputValue('#draft'),old);
 await page.click('#space');await page.waitForTimeout(300);assert.equal(await page.inputValue('#draft'),old+' ');
 await page.click('#backspace');await page.waitForTimeout(300);assert.equal(await page.inputValue('#draft'),old);
 await page.click('#copy');await page.click('#clear');assert.equal(await page.inputValue('#draft'),'');
 await page.locator('#draft').fill('Persisted');await page.reload();assert(await page.locator('#welcome-screen').isVisible());assert.equal(await page.inputValue('#draft'),'Persisted');
 for(const width of [375,768,1024,1440]){await page.setViewportSize({width,height:900});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));}
 await page.click('#read-guide');for(const width of [375,768,1440]){await page.setViewportSize({width,height:900});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));}
 await page.click('#open-workspace');await page.waitForTimeout(350);
 for(const width of [375,768,1024,1440]){await page.setViewportSize({width,height:900});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));}
 await page.setViewportSize({width:640,height:450});await page.evaluate(()=>document.documentElement.style.fontSize='200%');assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.evaluate(()=>document.documentElement.style.fontSize='');
 await page.emulateMedia({reducedMotion:'reduce'});assert.equal(await page.locator('#camera-toggle').evaluate(e=>getComputedStyle(e).transitionDuration),'0s');
 await page.click('#camera-toggle');await page.waitForTimeout(400);await page.click('#camera-toggle');await page.waitForTimeout(300);assert.equal(s.camera,'off');
 s.camera='error';s.message='Camera unavailable. Try again.';await page.waitForTimeout(400);assert((await page.textContent('#status')).includes('Camera unavailable'));
 await page.route('http://fsl.test/api/state',route=>route.abort());await page.waitForTimeout(400);assert((await page.textContent('#status')).includes('Connection lost'));
 await page.unroute('http://fsl.test/api/state');s.camera='off';await page.waitForTimeout(400);
 await page.setViewportSize({width:1440,height:1000});await page.screenshot({path:'tests/workspace.png',fullPage:true});
 assert.deepEqual(errors,[]);await browser.close();console.log('PASS: onboarding/back/focus, explicit camera start, automatic events before Space, deletion, normal typing, Help pause/Escape, mirror, modes, recording/cancel/progress, Enter accepts once, shortcut switch, text controls, draft persistence, four viewport widths; no browser JS errors. Recognition and camera mocked.');
})().catch(e=>{console.error(e);process.exit(1)});
