export type Mode = 'prop'|'fol'|'pa'|'recursive'|'mathlib';
export type Strategy = 'symbolic'|'ann'|'uct'|'puct'|'ann-puct'|'rl-dfs'|'rl-puct';
export type Problem = {mode:Mode; goal:string; premises:string[]; strategy:Strategy; depth:number; work:number; simulations:number; seed:number; lean:boolean};
export type Line = {number:number; formula:string; rule:string; scope:number[]; refs:number[]; blocks:number[]};
export type ProofNode = {formula:string; rule:string; children:ProofNode[]; term?:string};
export type Certificate = {schema:string; goal:string; premises:string[]; lines?:Line[]; proof?:ProofNode};
export type Result = {status:string; output:string; verified:boolean; lean:string; certificate:Certificate|null; source:string|null};
export type Job = {id:string;state:'queued'|'running'|'done';result:Result|null};
export type Health = {status:string;lean:boolean;ann:boolean;rl:boolean;mathlib_index:boolean};
export async function api<T>(path:string, init?:RequestInit):Promise<T>{
 const response=await fetch('/api/'+path,init); const data=await response.json();
 if(!response.ok) throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail??data));
 return data as T;
}
export function submit(problem:Problem){return api<{id:string}>('jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(problem)});}
export function download(name:string,content:string,type:string){const url=URL.createObjectURL(new Blob([content],{type})); const a=document.createElement('a'); a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
