import type {Problem} from './api';

export type SnapshotSeed={
  id:string;
  project_id:string;
  title:string;
  notes:string;
  problem:Problem;
  created_at:string;
};

export function problemKey(problem:Problem):string {

  return JSON.stringify(
    Object.entries({
      ...problem,
      premises:problem.premises.filter(p=>p.trim())
    }).sort(([a],[b])=>a<b?-1:a>b?1:0)
  );
}

export function documentName(value:string):string|null {

  const name=value.trim();

  return name.length>0&&name.length<=160
    ? name
    : null;
}
