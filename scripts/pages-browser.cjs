const assert=require("node:assert/strict");
const {spawn}=require("node:child_process");
const {readFile}=require("node:fs/promises");
const {join}=require("node:path");
const {chromium}=require("playwright");
(async()=>{
 const production=process.argv.includes("--production");
 const base=production?"https://aneesh495.github.io/matchpulse/":"http://127.0.0.1:9197/";
 const root=join(__dirname,"..","dist","pages");
 const server=production?null:spawn("python3",["-m","http.server","9197","--bind","127.0.0.1","--directory",root],{stdio:"ignore"});
 const browser=await chromium.launch({headless:true});
 try{
  if(!production)for(let i=0;i<60;i++){try{if((await fetch(base)).ok)break;}catch{}await new Promise(r=>setTimeout(r,100));}
  if(production)for(const name of ["index.html","assets/app.js","assets/browser.js","assets/browser-worker.js","assets/python/browser.py","assets/python/engine.py"]){
   const r=await fetch(base+name+"?r="+Date.now());assert(r.ok,name);assert.deepEqual(Buffer.from(await r.arrayBuffer()),await readFile(join(root,name)));
  }
  const page=await browser.newPage({viewport:{width:1280,height:850},acceptDownloads:true});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("request",r=>{if(!r.url().startsWith(base)&&!r.url().startsWith("blob:")&&!r.url().startsWith("data:"))errors.push(r.url());});
  await page.goto(base);
  try { await page.waitForFunction(()=>document.querySelector(".connection")?.textContent.includes("Local replay"),undefined,{timeout:30000}); }
  catch(e){ throw Error("Replay startup failed: "+JSON.stringify({body:(await page.locator("body").innerText()).slice(0,1400),errors,reason:e.message})); }
  await page.locator("#finish").click();
  await page.waitForFunction(()=>document.querySelector(".match-state").textContent==="FULL TIME",undefined,{timeout:120000});
  assert.match(await page.locator(".score strong").textContent(),/1\s*:\s*0/);
  await page.locator("#version").selectOption("28");
  await page.waitForFunction(()=>document.querySelector(".score strong").textContent.replace(/\s/g,"")==="1:0");
  await page.locator("#version").selectOption("30");
  await page.waitForFunction(()=>document.querySelector(".score strong").textContent.replace(/\s/g,"")==="0:0");
  await page.locator("#version").selectOption("latest");
  await page.waitForFunction(()=>document.querySelector(".score strong").textContent.replace(/\s/g,"")==="1:0");
  await page.locator("#step").click();
  await page.waitForFunction(()=>document.getElementById("play").textContent.includes("Replay complete"));
  await page.locator('nav [data-view="ticker"]').click();
  await page.getByText("23 eligible estimates",{exact:false}).waitFor();
  await page.locator('[data-compare="demo-p9"]').check();
  await page.locator('[data-compare="demo-p1"]').check();
  await page.locator("#compare-values").click();
  await page.locator(".compare-panel").waitFor();
  assert.equal(await page.locator(".compare-panel tbody tr").count(),2);
  assert.match(await page.locator(".compare-panel").textContent(),/Leo Marin/);
  await page.locator('.player-link[data-player="demo-p9"]').click();
  await page.getByText("EUR", {exact:false}).first().waitFor();
  await page.waitForFunction(()=>document.querySelector(".sale")!==null);
  await page.locator("#close-drawer").click();
  const d=page.waitForEvent("download");
  await page.getByRole("link",{name:"Export CSV"}).click();
  const csv=await readFile(await (await d).path(),"utf8");
  assert(csv.includes("person_id,name,match_id"));assert.equal(csv.trim().split("\n").length,24);
  await page.setViewportSize({width:390,height:844});
  const geom=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,overflow:[...document.querySelectorAll("body *")].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,8).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className),right:Math.round(e.getBoundingClientRect().right)}))}));
  assert(geom.scroll<=geom.width,JSON.stringify(geom));assert.deepEqual(errors,[]);
  console.log((production?"Production":"Local")+" browser: fictional native SQLite/WASM replay, VAR versions, actual 23 ticker estimates, comparison, later sale, CSV and mobile.");
 }finally{await browser.close();server?.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});
