export type Mode = 'prop'|'fol'|'pa'|'recursive'|'mathlib';
export type Strategy = 'symbolic'|'ann'|'uct'|'puct'|'ann-puct'|'rl-dfs'|'rl-puct';
export type Problem = {mode:Mode; goal:string; premises:string[]; strategy:Strategy; depth:number; work:number; simulations:number; seed:number; lean:boolean; query:string; library_timeout:number; candidates:number};
export type Line = {number:number; formula:string; rule:string; scope:number[]; refs:number[]; blocks:number[]};
export type ProofNode = {formula:string; rule:string; children:ProofNode[]; term?:string; template?:string; variable?:string};
export type Certificate = {schema:string; goal:string; premises:string[]; lines?:Line[]; subproofs?:{assumption:number;conclusion:number}[]; proof?:ProofNode};
export type RenderedFormula = {unicode:string; latex:string};
export type Preview = {valid:boolean; rendered:RenderedFormula|null};
export type Result = {status:string; output:string; verified:boolean; lean:string; certificate:Certificate|null; source:string|null; rendered?:Record<string,string>};
export type Job = {id:string;state:'queued'|'running'|'done';result:Result|null};
export type Health = {status:string;lean:boolean;ann:boolean;rl:boolean;mathlib_index:boolean};
export class ApiError extends Error {
 constructor(message:string, public readonly status:number){super(message);this.name='ApiError';}
}
export async function api<T>(path:string, init?:RequestInit):Promise<T>{
 let response:Response;
 try{response=await fetch('/api/'+path,init);}catch(e){
  if(init?.signal?.aborted)throw e;
  throw new ApiError('Cannot reach LOGOS API. Restart Studio and check the server terminal.',0);
 }
 const contentType=response.headers.get('content-type')??'';
 if(!contentType.includes('application/json'))throw new ApiError('LOGOS API returned a non-JSON response (HTTP '+response.status+'). Check the backend and port configuration.',0);
 let data;
 try{data=await response.json();}catch{throw new ApiError('LOGOS API returned invalid JSON. Check the backend connection.',0);}
 if(!response.ok){
  const detail=data?.detail;
  const message=Array.isArray(detail)?detail.map((item:{msg?:string;loc?:string[]})=>{
   const msg=(item.msg??'Invalid input').replace(/^Value error, /,'');
   const field=item.loc?.slice(1).join('.');
   return field?`${field}: ${msg}`:msg;
  }).join('\n'):typeof detail==='string'?detail:'Request failed ('+response.status+').';
  throw new ApiError(response.status===404?'LOGOS API endpoint unavailable. Restart the updated backend.':message,response.status);
 }
 if(data===null||typeof data!=='object')throw new ApiError('Unexpected LOGOS API response. Check the backend connection.',0);
 return data as T;
}
export function validate(problem:Problem,signal:AbortSignal){return api<Preview>('preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(problem),signal});}
export function submit(problem:Problem){return api<{id:string}>('jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(problem)});}
export function download(name:string,content:string,type:string){const url=URL.createObjectURL(new Blob([content],{type})); const a=document.createElement('a'); a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
