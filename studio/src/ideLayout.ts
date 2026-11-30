export type Layout = {
  left:number;
  right:number;
  explorer:boolean;
  inspector:boolean;
};

export type Side='left'|'right';

export const DEFAULT_LAYOUT:Layout={
  left:236,
  right:274,
  explorer:true,
  inspector:true
};

export const MIN_WIDTH=180;
export const MAX_WIDTH=360;
export const MAX_DOCUMENTS=4;

export const LAYOUT_KEY='logos-studio-layout-v1';

export function width(value:number){
  return Number.isFinite(value)
    ? Math.min(MAX_WIDTH,Math.max(MIN_WIDTH,Math.round(value)))
    : MIN_WIDTH;
}

export function parseLayout(raw:string|null):Layout{

  try{

    const value=JSON.parse(raw??'null');

    if(!value||typeof value!=='object')
      return {...DEFAULT_LAYOUT};

    return {
      left:typeof value.left==='number'
        ? width(value.left)
        : DEFAULT_LAYOUT.left,

      right:typeof value.right==='number'
        ? width(value.right)
        : DEFAULT_LAYOUT.right,

      explorer:typeof value.explorer==='boolean'
        ? value.explorer
        : true,

      inspector:typeof value.inspector==='boolean'
        ? value.inspector
        : true
    };

  }catch{
    return {...DEFAULT_LAYOUT};
  }
}

export type Documents={
  ids:number[];
  active:number;
  next:number;
};

export const INITIAL_DOCUMENTS:Documents={
  ids:[1],
  active:1,
  next:2
};

export function addDocument(state:Documents):Documents{

  if(state.ids.length>=MAX_DOCUMENTS)
    return state;

  return {
    ids:[...state.ids,state.next],
    active:state.next,
    next:state.next+1
  };
}

export function selectDocument(
  state:Documents,
  id:number
):Documents{

  return state.ids.includes(id)
    ? {...state,active:id}
    : state;
}

export function closeDocument(
  state:Documents,
  id:number
):Documents{

  const index=state.ids.indexOf(id);

  if(index<0||state.ids.length===1)
    return state;

  const ids=state.ids.filter(n=>n!==id);

  return {
    ...state,
    ids,
    active:state.active===id
      ? ids[Math.min(index,ids.length-1)]
      : state.active
  };
}
