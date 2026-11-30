export type GraphNode = {
  id:string;
  formula:string;
  canonical:string;
  rule:string;
  detail:string[];
  goal:boolean;
};

export type GraphEdge = {
  id:string;
  source:string;
  target:string;
  kind:'line'|'block'|'premise';
  label:string;
};

export type ProofGraph = {
  nodes:GraphNode[];
  edges:GraphEdge[];
};

type Line={
  number:number;
  formula:string;
  rule:string;
  scope:number[];
  refs:number[];
  blocks:number[];
};

type Tree={
  formula:string;
  rule:string;
  children:Tree[];
  term?:string;
  template?:string;
  variable?:string;
};

type Certificate={
  lines?:Line[];
  subproofs?:{
    assumption:number;
    conclusion:number;
  }[];
  proof?:Tree;
};

export function buildGraph(
  c:Certificate,
  rendered:Record<string,string>={}
):ProofGraph {

  const nodes:GraphNode[]=[];
  const edges:GraphEdge[]=[];

  const display=(s:string)=>
    Object.hasOwn(rendered,s)?rendered[s]:s;

  const add=(
    source:string,
    target:string,
    kind:GraphEdge['kind'],
    label:string
  )=>{
    edges.push({
      id:`e${edges.length+1}`,
      source,target,kind,label
    });
  };

  if(c.lines){

    const blocks=new Map(
      (c.subproofs??[]).map(
        b=>[b.assumption,b.conclusion]
      )
    );

    for(const l of c.lines){

      const id=`L${l.number}`;

      nodes.push({
        id,
        formula:display(l.formula),
        canonical:l.formula,
        rule:l.rule,
        detail:[
          `Line ${l.number}`,
          `Scope: ${l.scope.join(' / ')||'top level'}`
        ],
        goal:l===c.lines.at(-1)
      });

      for(const r of l.refs)
        add(`L${r}`,id,'line','');

      for(const start of l.blocks){

        const end=blocks.get(start);

        if(end===undefined)
          throw new Error(`Missing subproof ${start}`);

        add(
          `L${end}`,
          id,
          'block',
          `${start}–${end}`
        );
      }
    }

  }else if(c.proof){

    const stack=[
      {node:c.proof,id:'T1',depth:0}
    ];

    while(stack.length){

      const {node,id,depth}=stack.pop()!;

      if(
        nodes.length>=10000 ||
        depth>128 ||
        node.children.length>3
      )
        throw new Error('Proof tree exceeds graph limits');

      const detail=[
        `Occurrence ${id.slice(1)}`
      ];

      if(node.term!==undefined)
        detail.push(`Term: ${node.term}`);

      if(node.template!==undefined)
        detail.push(`Template: ${node.template}`);

      if(node.variable!==undefined)
        detail.push(`Variable: ${node.variable}`);

      nodes.push({
        id,
        formula:display(node.formula),
        canonical:node.formula,
        rule:node.rule,
        detail,
        goal:id==='T1'
      });

      for(let i=node.children.length-1;i>=0;i--){

        const child=`${id}.${i+1}`;

        stack.push({
          node:node.children[i],
          id:child,
          depth:depth+1
        });
      }

      node.children.forEach(
        (_,i)=>add(
          `${id}.${i+1}`,
          id,
          'premise',
          String(i+1)
        )
      );
    }
  }

  return {nodes,edges};
}

export function layoutGraph(graph:ProofGraph){

  const incoming=new Map(
    graph.nodes.map(n=>[n.id,0])
  );

  if(incoming.size!==graph.nodes.length)
    throw new Error('Duplicate graph node');

  const outgoing=new Map(
    graph.nodes.map(n=>[n.id,[] as string[]])
  );

  const ranks=new Map(
    graph.nodes.map(n=>[n.id,0])
  );

  for(const e of graph.edges){

    if(!incoming.has(e.source)||!incoming.has(e.target))
      throw new Error('Missing graph endpoint');

    incoming.set(
      e.target,
      incoming.get(e.target)!+1
    );

    outgoing.get(e.source)!.push(e.target);
  }

  const queue=graph.nodes
    .filter(n=>incoming.get(n.id)===0)
    .map(n=>n.id);

  for(let i=0;i<queue.length;i++){

    const id=queue[i];

    for(const target of outgoing.get(id)!){

      ranks.set(
        target,
        Math.max(
          ranks.get(target)!,
          ranks.get(id)!+1
        )
      );

      incoming.set(
        target,
        incoming.get(target)!-1
      );

      if(incoming.get(target)===0)
        queue.push(target);
    }
  }

  if(queue.length!==graph.nodes.length)
    throw new Error('Cyclic proof dependency');

  const layers=new Map<number,string[]>();

  for(const n of graph.nodes){

    const rank=ranks.get(n.id)!;

    if(!layers.has(rank))
      layers.set(rank,[]);

    layers.get(rank)!.push(n.id);
  }

  const positions=new Map<
    string,
    {x:number;y:number}
  >();

  for(const [rank,ids] of layers){

    ids.forEach((id,i)=>
      positions.set(id,{
        x:(i-(ids.length-1)/2)*280,
        y:rank*150
      })
    );
  }

  return positions;
}

export function dependencies(
  graph:ProofGraph,
  id:string
):Set<string>{

  const reverse=new Map<string,string[]>();

  for(const e of graph.edges){

    if(!reverse.has(e.target))
      reverse.set(e.target,[]);

    reverse.get(e.target)!.push(e.source);
  }

  const visited=new Set<string>();
  const stack=[id];

  while(stack.length){

    const next=stack.pop()!;

    if(visited.has(next))continue;

    visited.add(next);

    stack.push(...(reverse.get(next)??[]));
  }

  return visited;
}
