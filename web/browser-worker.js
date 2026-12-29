importScripts("./pyodide/pyodide.js");
const sources=["__init__.py","contracts.py","storage.py","identity.py","context.py","ratings.py","valuation.py","engine.py","demo.py","rpc.py","browser.py"];
const ready=(async()=>{
 const py=await loadPyodide({indexURL:new URL("./pyodide/",self.location.href).href});
 await py.loadPackage("sqlite3");
 py.FS.mkdirTree("/studio/matchpulse");
 for(const name of sources){
  const r=await fetch("./python/"+name);if(!r.ok)throw Error("Research source unavailable.");
  py.FS.writeFile("/studio/matchpulse/"+name,new Uint8Array(await r.arrayBuffer()));
 }
 py.runPython("import sys; sys.path.insert(0,'/studio'); from matchpulse.browser import browser_dispatch");
 return py.globals.get("browser_dispatch");
})();
let queue=Promise.resolve();
self.onmessage=({data})=>{queue=queue.then(async()=>{
 try{const run=await ready;self.postMessage({id:data.id,...JSON.parse(run(data.operation,JSON.stringify(data.args)))});}
 catch(e){self.postMessage({id:data.id,error:String(e.message??e)});}
});};
