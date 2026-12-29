import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { loadPyodide } from "../dist/pages/assets/pyodide/pyodide.mjs";
const py = await loadPyodide({indexURL:process.cwd()+"/dist/pages/assets/pyodide/"});
await py.loadPackage("sqlite3");
py.FS.mkdirTree("/studio/matchpulse");
for (const name of ["__init__.py","contracts.py","storage.py","identity.py","context.py","ratings.py","valuation.py","engine.py","demo.py","rpc.py","browser.py"])
 py.FS.writeFile("/studio/matchpulse/"+name,new Uint8Array(await readFile("dist/pages/assets/python/"+name)));
py.runPython("import sys;sys.path.insert(0,'/studio');from matchpulse.browser import browser_dispatch");
const run=py.globals.get("browser_dispatch");
const raw=(op,args={})=>JSON.parse(run(op,JSON.stringify(args)));
const req=(op,args={})=>{const r=raw(op,args);assert.equal(r.error,undefined,r.error);return r.value;};
try{
 assert.equal(req("state").seq,0);
 const final=req("step",{finish:true});
 assert.deepEqual(final.snapshot.matches[0].score,[1,0]);
 assert.equal(final.snapshot.matches[0].version,37);
 assert.equal(final.snapshot.ticker.length,23);
 assert.deepEqual(req("match",{id:"demo-harbor-athletic",version:28}).score,[1,0]);
 assert.deepEqual(req("match",{id:"demo-harbor-athletic",version:30}).score,[0,0]);
 assert.equal(req("step").done,true);
 assert.equal(req("history",{id:"demo-p9"}).transactions.length,1);
 assert.equal(req("compare",{ids:["demo-p9","demo-p1"]}).players.length,2);
 assert.equal(req("csv").trim().split("\n").length,24);
 assert.match(raw("step").error,/complete/);
 assert.match(raw("ingest").error,/only/);
 console.log("Native Python SQLite WASM: exact v28 goal, v30 VAR, v37 final, 23 estimates, separate later sale, CSV and bounded replay.");
}finally{run.destroy();}
