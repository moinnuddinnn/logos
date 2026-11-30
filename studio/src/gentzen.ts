export type TreeNode = {
  formula:string;
  rule:string;
  children:TreeNode[];
  term?:string;
  template?:string;
  variable?:string;
};

const labels:Record<string,string>={
  hyp:'Hyp', true_intro:'⊤I', eq_refl:'=R',
  and_intro:'∧I', and_left:'∧E₁', and_right:'∧E₂',
  or_left:'∨I₁', or_right:'∨I₂', or_elim:'∨E',
  imp_intro:'→I', imp_elim:'→E', not_intro:'¬I',
  not_elim:'¬E', false_elim:'⊥E', dne:'DNE',
  iff_intro:'↔I', iff_left:'↔E₁', iff_right:'↔E₂',
  forall_intro:'∀I', forall_elim:'∀E',
  exists_intro:'∃I', exists_elim:'∃E',
  eq_sym:'=Sym', eq_trans:'=Trans', eq_subst:'=Subst'
};

export function ruleLabel(rule:string):string {
  return Object.hasOwn(labels,rule)?labels[rule]:rule;
}

export function branchNote(rule:string,index:number):string {
  if(rule==='imp_intro'||rule==='not_intro')
    return 'Under temporary assumption';

  if(rule==='or_elim'&&index===1) return 'Left case';
  if(rule==='or_elim'&&index===2) return 'Right case';

  if(rule==='exists_elim'&&index===1)
    return 'Witness assumption';

  return '';
}

export function metadata(node:TreeNode):string[] {
  const result:string[]=[];

  if(node.term!==undefined)
    result.push('Term: '+node.term);

  if(node.template!==undefined)
    result.push('Template: '+node.template);

  if(node.variable!==undefined)
    result.push('Variable: '+node.variable);

  return result;
}

export type Entry={
  id:string;
  parent:string|null;
  depth:number;
  node:TreeNode;
  children:string[];
  note:string;
};

export function indexTree(root:TreeNode):Map<string,Entry> {
  const entries=new Map<string,Entry>();

  const stack:Entry[]=[{
    id:'1',
    parent:null,
    depth:0,
    node:root,
    children:[],
    note:''
  }];

  while(stack.length){
    const entry=stack.pop()!;

    if(entries.size>=10000||
       entry.depth>128||
       entry.node.children.length>3)
      throw new Error('Proof display resource limit exceeded');

    entry.children=entry.node.children.map(
      (_,i)=>`${entry.id}.${i+1}`
    );

    entries.set(entry.id,entry);

    for(let i=entry.children.length-1;i>=0;i--){
      stack.push({
        id:entry.children[i],
        parent:entry.id,
        depth:entry.depth+1,
        node:entry.node.children[i],
        children:[],
        note:branchNote(entry.node.rule,i)
      });
    }
  }

  return entries;
}

export function shownFormula(
  node:TreeNode,
  rendered:Record<string,string>={}
):string {
  return Object.hasOwn(rendered,node.formula)
    ? rendered[node.formula]
    : node.formula;
}

export function treeText(
  entries:ReadonlyMap<string,Entry>,
  rendered:Record<string,string>={}
):string {
  return Array.from(entries.values(),entry=>{
    const detail=[
      entry.node.rule,
      ...metadata(entry.node),
      entry.note
    ].filter(Boolean).join('; ');

    return `${'  '.repeat(entry.depth)}${entry.id} ${shownFormula(entry.node,rendered)} [${detail}]`;
  }).join('\n')+'\n';
}
