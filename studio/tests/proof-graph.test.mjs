import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildGraph,
  layoutGraph,
  dependencies
} from '../src/proofGraph.ts';

const line=(
  number,formula,rule,
  scope=[],refs=[],blocks=[]
)=>({
  number,formula,rule,scope,refs,blocks
});

const prop={
  lines:[
    line(1,'P','assume',[1]),
    line(2,'P','reit',[1],[1]),
    line(3,'P -> P','imp_intro',[],[],[1])
  ],
  subproofs:[
    {assumption:1,conclusion:2}
  ]
};

const h={
  formula:'P(a)',
  rule:'hyp',
  children:[]
};

const tree={
  proof:{
    formula:'P(a) & P(a)',
    rule:'and_intro',
    children:[h,h]
  }
};

test('Fitch citations preserve discharged block range',()=>{

  const g=buildGraph(prop);

  assert.deepEqual(
    g.edges.map(
      e=>[e.source,e.target,e.kind,e.label]
    ),
    [
      ['L1','L2','line',''],
      ['L2','L3','block','1–2']
    ]
  );

  assert.equal(g.nodes[2].goal,true);
});

test('tree occurrences remain distinct and ordered',()=>{

  const g=buildGraph(tree);

  assert.deepEqual(
    g.nodes.map(n=>n.id),
    ['T1','T1.1','T1.2']
  );

  assert.deepEqual(
    g.edges.map(
      e=>[e.source,e.target,e.label]
    ),
    [
      ['T1.1','T1','1'],
      ['T1.2','T1','2']
    ]
  );
});

test('layout respects every edge direction',()=>{

  for(const c of [prop,tree]){

    const g=buildGraph(c);
    const p=layoutGraph(g);

    for(const e of g.edges)
      assert.ok(
        p.get(e.source).y<p.get(e.target).y
      );

    assert.equal(
      new Set(
        [...p.values()].map(v=>`${v.x},${v.y}`)
      ).size,
      g.nodes.length
    );
  }
});

test('dependency traversal excludes unrelated occurrences',()=>{

  const g=buildGraph(tree);

  assert.deepEqual(
    [...dependencies(g,'T1.1')],
    ['T1.1']
  );

  assert.equal(
    dependencies(g,'T1').size,
    3
  );
});

test('rendered metadata does not mutate certificate',()=>{

  const before=JSON.stringify(tree);

  const g=buildGraph(tree,{
    'P(a) & P(a)':'P(a) ∧ P(a)'
  });

  assert.equal(
    g.nodes[0].formula,
    'P(a) ∧ P(a)'
  );

  assert.equal(
    g.nodes[0].canonical,
    'P(a) & P(a)'
  );

  assert.equal(
    JSON.stringify(tree),
    before
  );
});

test('missing subproofs and graph endpoints fail explicitly',()=>{

  assert.throws(
    ()=>buildGraph({...prop,subproofs:[]}),
    /Missing subproof/
  );

  const g=buildGraph(prop);

  g.edges[0].source='missing';

  assert.throws(
    ()=>layoutGraph(g),
    /Missing graph endpoint/
  );
});

test('cyclic dependencies fail explicitly',()=>{

  const g=buildGraph(prop);

  g.edges.push({
    id:'cycle',
    source:'L3',
    target:'L1',
    kind:'line',
    label:''
  });

  assert.throws(
    ()=>layoutGraph(g),
    /Cyclic/
  );
});

test('parallel citations retain distinct edge identities',()=>{

  const g=buildGraph({
    lines:[
      line(1,'P','premise'),
      line(2,'P & P','and_intro',[],[1,1])
    ]
  });

  assert.equal(
    new Set(g.edges.map(e=>e.id)).size,
    2
  );

  assert.equal(
    layoutGraph(g).get('L2').y,
    150
  );
});
