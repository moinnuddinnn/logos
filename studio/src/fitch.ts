export type FitchLine = {
  number:number;
  formula:string;
  rule:string;
  scope:number[];
  refs:number[];
  blocks:number[];
};

export type ClosedBlock = {
  assumption:number;
  conclusion:number;
};

export type Citation = {
  kind:'line'|'block';
  start:number;
  end:number;
  label:string;
};

const rules:Record<string,[string,string]> = {
  premise:['Premise','An original premise of the derivation.'],
  assume:['Assumption','A temporary assumption opening a subproof.'],
  reit:['R','Reiterate a visible formula.'],

  and_intro:['∧I','Introduce a conjunction from its two conjuncts.'],
  and_left:['∧E₁','Extract the left conjunct.'],
  and_right:['∧E₂','Extract the right conjunct.'],

  or_left:['∨I₁','Introduce a disjunction from its left disjunct.'],
  or_right:['∨I₂','Introduce a disjunction from its right disjunct.'],
  or_elim:['∨E','Use two closed cases with the same conclusion.'],

  imp_elim:['→E','Apply an implication to its antecedent.'],
  imp_intro:['→I','Discharge an assumption to introduce an implication.'],

  not_intro:['¬I','Discharge an assumption that led to contradiction.'],
  not_elim:['¬E','Derive falsehood from a formula and its negation.'],

  false_elim:['⊥E','Infer a formula from falsehood.'],
  true_intro:['⊤I','Introduce the truth constant.'],

  dne:['DNE','Eliminate double negation in classical logic.'],

  iff_intro:['↔I','Combine two opposite implications.'],
  iff_left:['↔E₁','Extract the forward implication.'],
  iff_right:['↔E₂','Extract the reverse implication.'],
};

export function ruleInfo(rule:string):[string,string] {
  return Object.hasOwn(rules,rule)
    ? rules[rule]
    : [rule,'Unrecognized display label.'];
}

export function fitchRows(
  lines:readonly FitchLine[],
  blocks:readonly ClosedBlock[],
  rendered:Record<string,string>={}
) {
  const byStart=new Map(
    blocks.map(block=>[
      block.assumption,
      block.conclusion
    ])
  );

  return lines.map(line=>{
    const citations:Citation[]=line.refs.map(n=>({
      kind:'line',
      start:n,
      end:n,
      label:String(n)
    }));

    for(const start of line.blocks) {
      const end=byStart.get(start);

      if(end===undefined)
        throw new Error(`Missing subproof ${start}`);

      citations.push({
        kind:'block',
        start,
        end,
        label:`${start}–${end}`
      });
    }

    return {
      number:line.number,

      formula:Object.hasOwn(rendered,line.formula)
        ? rendered[line.formula]
        : line.formula,

      canonical:line.formula,

      rule:line.rule,

      rails:line.scope.map(id=>({
        id,
        opens:id===line.number,
        closes:byStart.get(id)===line.number
      })),

      citations,
    };
  });
}

export function fitchText(
  rows:ReturnType<typeof fitchRows>
):string {
  const width=String(rows.at(-1)?.number??0).length;

  return rows.map(row=>{
    const scope=row.rails.map(rail=>
      rail.opens&&rail.closes?'▣ ':
      rail.opens?'┌ ':
      rail.closes?'└ ':'│ '
    ).join('');

    const refs=row.citations.map(c=>c.label).join(', ');

    return `${String(row.number).padStart(width)}  ${scope}${row.formula}    ${ruleInfo(row.rule)[0]}${refs?' '+refs:''}`;

  }).join('\n')+'\n';
}
