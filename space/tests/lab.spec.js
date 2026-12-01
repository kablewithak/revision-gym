import {test,expect} from "@playwright/test";
const configurations=[{name:"desktop",width:1440,height:1000,deviceScaleFactor:1},{name:"tablet",width:820,height:1180,deviceScaleFactor:2},{name:"mobile",width:390,height:844,deviceScaleFactor:2}];
for(const {name,width,height,deviceScaleFactor} of configurations){
 test(name+" geometry and visual contact sheet",async({browser},testInfo)=>{
  const page=await browser.newPage({viewport:{width,height},deviceScaleFactor,reducedMotion:"reduce"});const errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.goto("/lab.html");await page.waitForFunction(()=>window.revisionLab?.snapshot());
  await expect(page.locator("#scene-error")).toBeHidden();
  for(const [time,separation,angle,label] of [[0,100,0,"original"],[1,100,0,"message"],[2,25,-35,"report-quarter"],[2,50,0,"report-half"],[3,100,35,"divergence"],[4,100,0,"consequence"],[4,0,0,"aligned"],[0,100,0,"rewound"]]){
   const state=await page.evaluate(({time,separation,angle})=>{window.revisionLab.configure(separation,angle);window.revisionLab.seek(time);return window.revisionLab.snapshot()},{time,separation,angle});
   expect(state.connections.length).toBe(23);
   for(const e of state.connections){expect(e.error).toBeLessThan(1e-5);expect(e.modelError).toBeLessThan(1e-5)}
   for(const q of state.projected){expect(q.x).toBeGreaterThanOrEqual(0);expect(q.x).toBeLessThanOrEqual(state.viewport.width);expect(q.y).toBeGreaterThanOrEqual(0);expect(q.y).toBeLessThanOrEqual(state.viewport.height);expect(Math.abs(q.z)).toBeLessThanOrEqual(1)}
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
   const labels=await page.evaluate(()=>{const host=document.querySelector("#scene").getBoundingClientRect();const boxes=[...document.querySelectorAll(".scene-label:not([hidden])")].map(e=>e.getBoundingClientRect());return {clipped:boxes.some(r=>r.left<host.left||r.right>host.right||r.top<host.top||r.bottom>host.bottom),overlap:boxes.some((a,i)=>boxes.slice(i+1).some(b=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top))}});
   expect(labels).toEqual({clipped:false,overlap:false});
   await page.locator(".scene-panel").screenshot({path:testInfo.outputPath(label+".png"),animations:"disabled"});
  }
  await page.getByRole("button",{name:"Next event"}).click();await expect(page.locator("#lab-event-title")).toHaveText("A message arrives");
  await page.locator("#lab-time").focus();await page.keyboard.press("End");await expect(page.locator("#lab-event-title")).toHaveText("The objective hides the mistake");
  await page.getByRole("button",{name:"Reset",exact:true}).click();await expect(page.locator("#lab-event-title")).toHaveText("A valid commitment");
  expect(errors).toEqual([]);await page.close();
 });
}
test("live playback can be interrupted and rewound",async({page})=>{
 await page.goto("/lab.html");await page.waitForFunction(()=>window.revisionLab?.snapshot());
 await page.getByRole("button",{name:"Play sequence"}).click();
 await page.waitForFunction(()=>window.revisionLab.snapshot().pose.time>.1);
 await page.getByRole("button",{name:"Pause",exact:true}).click();
 const paused=await page.evaluate(()=>window.revisionLab.snapshot().pose.time);
 await page.waitForTimeout(250);
 expect(await page.evaluate(()=>window.revisionLab.snapshot().pose.time)).toBe(paused);
 await page.getByRole("button",{name:"Reset",exact:true}).click();
 expect(await page.evaluate(()=>window.revisionLab.snapshot().pose.time)).toBe(0);
});