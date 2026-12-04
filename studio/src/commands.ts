export type PaletteKind='commands'|'symbols';

export type Command={
  id:string;
  label:string;
  keywords?:string;
  shortcut?:string;
  disabled?:boolean;
  run:()=>void;
};

export function searchCommands<
  T extends Pick<Command,'label'|'keywords'|'shortcut'>
>(
  items:readonly T[],
  query:string
):T[]{

  const words=query.trim()
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean);

  return items.filter(item=>{

    const haystack=[
      item.label,
      item.keywords,
      item.shortcut
    ].join(' ').toLowerCase();

    return words.every(
      word=>haystack.includes(word)
    );
  });
}

export function moveSelection(
  items:readonly Command[],
  current:string,
  delta:1|-1
):string{

  const enabled=items.filter(
    item=>!item.disabled
  );

  if(!enabled.length)return '';

  const index=enabled.findIndex(
    item=>item.id===current
  );

  if(index<0)
    return enabled[
      delta===1?0:enabled.length-1
    ].id;

  return enabled[
    (index+delta+enabled.length)%enabled.length
  ].id;
}

type Key=Pick<
  KeyboardEvent,
  'key'|'ctrlKey'|'altKey'|'shiftKey'|
  'metaKey'|'repeat'|'isComposing'
>;

export function shortcutFor(event:Key):string|null{

  if(
    event.repeat||
    event.isComposing||
    event.metaKey
  )return null;

  const key=event.key.toLowerCase();

  const {
    ctrlKey:ctrl,
    altKey:alt,
    shiftKey:shift
  }=event;

  if(ctrl&&!alt&&shift&&key==='p')
    return 'palette';

  if(ctrl&&!alt&&shift&&key==='m')
    return 'symbols';

  if(ctrl&&!alt&&!shift&&key==='enter')
    return 'prove';

  if(ctrl&&!alt&&!shift&&key==='s')
    return 'save';

  if(ctrl&&alt&&!shift&&key==='n')
    return 'new';

  if(!ctrl&&alt&&!shift&&/^[1-4]$/.test(key))
    return 'tab-'+key;

  return null;
}

export type SymbolEntry={
  label:string;
  text:string;
  keywords:string;
};

export function mathematicalSymbols(
  mode:'prop'|'fol'|'pa'|'recursive'|'mathlib'
):SymbolEntry[]{

  const entries:SymbolEntry[]=[

    {
      label:'Conjunction ∧',
      text:'∧',
      keywords:'and'
    },

    {
      label:'Disjunction ∨',
      text:'∨',
      keywords:'or'
    },

    {
      label:'Negation ¬',
      text:'¬',
      keywords:'not'
    },

    {
      label:'Implication →',
      text:'→',
      keywords:'implies conditional'
    },

    {
      label:'Biconditional ↔',
      text:'↔',
      keywords:'iff equivalence'
    },

    {
      label:'Truth ⊤',
      text:'⊤',
      keywords:'true top'
    },

    {
      label:'Falsehood ⊥',
      text:'⊥',
      keywords:'false bottom contradiction'
    }
  ];

  if(mode==='prop')return entries;

  const body=mode==='fol'?'P(x)':'x = x';

  entries.push(

    {
      label:'Universal quantifier ∀',
      text:'∀',
      keywords:'forall all'
    },

    {
      label:'Existential quantifier ∃',
      text:'∃',
      keywords:'exists some'
    },

    {
      label:'Universal formula template',
      text:`∀ x, ${body}`,
      keywords:'forall'
    },

    {
      label:'Existential formula template',
      text:`∃ x, ${body}`,
      keywords:'exists'
    },

    {
      label:'Equality =',
      text:'=',
      keywords:'equal'
    },

    {
      label:'Addition +',
      text:'+',
      keywords:'sum add'
    },

    {
      label:'Multiplication ×',
      text:'×',
      keywords:'product mul'
    },

    {
      label:'Successor function',
      text:'succ(x)',
      keywords:'succ'
    },

    {
      label:'Zero constant',
      text:'zero',
      keywords:'0'
    }
  );

  if(mode==='mathlib')entries.push(

    {
      label:'Primality predicate',
      text:'Prime(x)',
      keywords:'prime'
    },

    {
      label:'Coprimality predicate',
      text:'Coprime(x,y)',
      keywords:'coprime'
    },

    {
      label:'Divisibility predicate',
      text:'Dvd(x,y)',
      keywords:'divides'
    },

    {
      label:'Natural division function',
      text:'div(x,y)',
      keywords:'division'
    }
  );

  return entries;
}
