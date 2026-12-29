/** Hosted frontend only: fixed protocol to the original Python replay core in a worker. */
export const hosted = document.documentElement.dataset.mode === "browser";
type Wait = {resolve:(value:unknown)=>void,reject:(error:Error)=>void,timer:ReturnType<typeof setTimeout>};
let worker:Worker|null=null;
const pending = new Map<number,Wait>();
let serial=0;
function getWorker():Worker {
 if(worker)return worker;
 worker=new Worker(new URL("./browser-worker.js",import.meta.url));
 worker.onmessage=({data})=>{
  const w=pending.get(data.id);if(!w)return;pending.delete(data.id);clearTimeout(w.timer);
  data.error?w.reject(Error(data.error)):w.resolve(data.value);
 };
 worker.onerror=()=>{for(const w of pending.values()){clearTimeout(w.timer);w.reject(Error("Browser research engine could not start."));}pending.clear();};
 return worker;
}
function request(operation:string,args:unknown,signal?:AbortSignal):Promise<unknown>{
 if(signal?.aborted)return Promise.reject(new DOMException("Request cancelled","AbortError"));
 return new Promise((resolve,reject)=>{
  const id=++serial;
  const aborted=()=>{const w=pending.get(id);if(w){pending.delete(id);clearTimeout(w.timer);reject(new DOMException("Request cancelled","AbortError"));}};
  const timer=setTimeout(()=>{pending.delete(id);signal?.removeEventListener("abort",aborted);reject(Error("Local research engine timed out. Reload to retry."));},120000);
  pending.set(id,{resolve:v=>{signal?.removeEventListener("abort",aborted);resolve(v);},reject:e=>{signal?.removeEventListener("abort",aborted);reject(e);},timer});
  signal?.addEventListener("abort",aborted,{once:true});
  getWorker().postMessage({id,operation,args});
 });
}
export async function browserApi<T>(path:string,body?:unknown,signal?:AbortSignal):Promise<T>{
 const [route="",query=""]=path.split("?",2);
 const params=new URLSearchParams(query);
 const args:Record<string,unknown>={};
 for(const key of ["as_of","valid_at","evaluated_at"])if(params.has(key))args[key]=params.get(key);
 let operation=route;
 const m=/^matches\/([^/]+)$/.exec(route);
 const h=/^players\/([^/]+)\/history$/.exec(route);
 if(m){operation="match";args.id=decodeURIComponent(m[1]!);if(params.has("version"))args.version=Number(params.get("version"));}
 if(h){operation="history";args.id=decodeURIComponent(h[1]!);}
 if(route==="compare")args.ids=(params.get("ids")??"").split(",").filter(Boolean);
 if(route==="export.csv")operation="csv";
 if(route==="replay/step")return await request("step",body??{},signal) as T;
 if(body!==undefined)throw Error("This browser edition permits only the built-in fictional replay.");
 if(!["state","matches","coverage","match","history","ticker","compare","csv"].includes(operation))throw Error("Unsupported browser route.");
 return await request(operation,args,signal) as T;
}
export async function downloadTicker(path:string){
 const csv=await browserApi<string>(path.replace(/^\/api\//,""));
 const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
 const a=document.createElement("a");a.href=url;a.download="matchpulse-estimates.csv";a.click();
 setTimeout(()=>URL.revokeObjectURL(url),30000);
}
