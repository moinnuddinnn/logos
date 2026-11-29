export type MathMode = 'prop' | 'fol' | 'pa' | 'recursive' | 'mathlib';

export type Suggestion = {
  label: string;
  insertText: string;
  detail: string;
  snippet?: boolean;
};

const operators: Suggestion[] = [
  {label:'and', insertText:'∧', detail:'Conjunction: both propositions hold.'},
  {label:'or', insertText:'∨', detail:'Disjunction: at least one proposition holds.'},
  {label:'not', insertText:'¬', detail:'Negation: denies a formula.'},
  {label:'implies', insertText:'→', detail:'Implication: antecedent implies consequent.'},
  {label:'iff', insertText:'↔', detail:'Biconditional: implication in both directions.'},
  {label:'true', insertText:'⊤', detail:'Truth constant.'},
  {label:'false', insertText:'⊥', detail:'Falsehood constant.'},
];

function call(label:string, detail:string, arity:number):Suggestion {
  const args = Array.from(
    {length:arity},
    (_, i) => '${' + (i+1) + ':' + (i ? 'y' : 'x') + '}'
  );

  return {
    label,
    insertText:label+'('+args.join(', ')+')',
    detail,
    snippet:true
  };
}

export function vocabulary(mode:MathMode):Suggestion[] {
  const items = [...operators];

  if(mode==='prop') return items;

  const body = mode==='fol' ? 'P(x)' : 'x = x';

  items.push(
    {
      label:'forall',
      insertText:'∀ ${1:x}, ${0:'+body+'}',
      detail:'Universal quantification. Body extends to the enclosing closing parenthesis or end.',
      snippet:true
    },
    {
      label:'exists',
      insertText:'∃ ${1:x}, ${0:'+body+'}',
      detail:'Existential quantification. A witness exists.',
      snippet:true
    },
    {
      label:'zero',
      insertText:'zero',
      detail:'Zero-arity function symbol.'
    },
    call('succ','Successor function (uninterpreted in general FOL).',1),
    call('add','Addition function; x + y is equivalent notation.',2),
    call('mul','Multiplication function; x * y is equivalent notation.',2),
  );

  if(mode==='mathlib') items.push(
    call('Prime','Natural-number primality predicate.',1),
    call('Coprime','Natural-number coprimality predicate.',2),
    call('Le','Less than or equal (Nat).',2),
    call('Lt','Strictly less than (Nat).',2),
    call('Dvd','Divisibility predicate (Nat).',2),
    ...['sub','div','mod','pow','gcd'].map(
      n=>call(n,'Mathlib natural-number function.',2)
    ),
    call('factorial','Natural-number factorial.',1),
  );

  return items;
}

const identifier = /^[A-Za-z_][A-Za-z_0-9]*$/;
const reserved = new Set(['forall','exists','true','false']);

// Advisory lexical scope for a possibly incomplete editor buffer.
// The backend parser remains authoritative.
export function visibleBinders(prefix:string):string[] {
  if(prefix.length>4000) return [];

  const tokens=prefix.match(/[A-Za-z_][A-Za-z_0-9]*|[^\s]/g) ?? [];

  const scopes:{depth:number; names:string[]}[]=[];
  let depth=0;

  for(let i=0;i<tokens.length;i++) {
    const token=tokens[i];

    if(token==='(') depth++;

    else if(token===')') {
      if(depth===0) return [];

      while(
        scopes.length &&
        scopes[scopes.length-1].depth>=depth
      ) scopes.pop();

      depth--;

    } else if(['forall','exists','∀','∃'].includes(token)) {
      const names:string[]=[];
      let j=i+1;

      while(
        j<tokens.length &&
        identifier.test(tokens[j]) &&
        !reserved.has(tokens[j])
      ) {
        names.push(tokens[j++]);
      }

      if(
        !names.length ||
        new Set(names).size!==names.length ||
        !['.',','].includes(tokens[j])
      ) return [];

      scopes.push({depth,names});
      i=j;
    }
  }

  return [
    ...new Set(
      scopes.reverse().flatMap(scope=>scope.names)
    )
  ];
}

export function suggestions(
  mode:MathMode,
  prefix:string
):Suggestion[] {
  const binders=mode==='prop'
    ? []
    : visibleBinders(prefix).map(label=>({
        label,
        insertText:label,
        detail:'In-scope binder (lexical suggestion).',
      }));

  if(prefix.endsWith('?')) return binders;

  const names=new Set(binders.map(item=>item.label));

  return [
    ...binders,
    ...vocabulary(mode).filter(item=>!names.has(item.label))
  ];
}

export function offsetToUtf16(source:string,offset:number):number {
  return Array.from(source)
    .slice(0,Math.max(0,offset))
    .join('')
    .length;
}
