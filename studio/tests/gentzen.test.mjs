import test from 'node:test';
import assert from 'node:assert/strict';

import {
  indexTree,
  ruleLabel,
  branchNote,
  metadata,
  shownFormula,
  treeText
} from '../src/gentzen.ts';

const leaf=(formula)=>({
  formula,rule:'hyp',children:[]
});

const root={
  formula:'Q',
  rule:'imp_elim',
  children:[leaf('P -> Q'),leaf('P')]
};

test('certificate child order and parent links',()=>{
  const tree=indexTree(root);

  assert.deepEqual(
    [...tree.keys()],
    ['1','1.1','1.2']
  );

  assert.deepEqual(
    tree.get('1').children,
    ['1.1','1.2']
  );

  assert.equal(tree.get('1.2').parent,'1');
  assert.equal(tree.get('1.1').node.formula,'P -> Q');
});

test('repeated hypotheses retain distinct occurrences',()=>{
  const h=leaf('P');

  const tree=indexTree({
    formula:'P & P',
    rule:'and_intro',
    children:[h,h]
  });

  assert.equal(tree.size,3);
});

test('scoped branches are annotated by kernel rule',()=>{
  assert.equal(branchNote('or_elim',0),'');
  assert.equal(branchNote('or_elim',1),'Left case');
  assert.equal(branchNote('or_elim',2),'Right case');
  assert.equal(branchNote('exists_elim',1),'Witness assumption');

  assert.equal(
    branchNote('imp_intro',0),
    'Under temporary assumption'
  );
});

test('equality metadata preserved',()=>{
  const node={
    ...root,
    rule:'eq_subst',
    template:'P(?x)',
    variable:'x'
  };

  assert.deepEqual(
    metadata(node),
    ['Template: P(?x)','Variable: x']
  );

  assert.deepEqual(
    metadata({...root,term:'a'}),
    ['Term: a']
  );
});

test('rule labels and canonical fallback',()=>{
  assert.equal(ruleLabel('forall_intro'),'∀I');
  assert.equal(ruleLabel('eq_subst'),'=Subst');
  assert.equal(ruleLabel('constructor'),'constructor');
  assert.equal(shownFormula(root,{}),'Q');
});

test('export preserves order and does not mutate certificate',()=>{
  const before=JSON.stringify(root);

  const text=treeText(
    indexTree(root),
    {'P -> Q':'P → Q'}
  );

  assert.match(
    text,
    /1 Q \[imp_elim\]\n  1\.1 P → Q \[hyp\]\n  1\.2 P \[hyp\]/
  );

  assert.equal(JSON.stringify(root),before);
});

test('resource limits reject over-deep trees and excess children',()=>{
  let node=leaf('P');

  for(let i=0;i<129;i++)
    node={formula:'P',rule:'dne',children:[node]};

  assert.throws(
    ()=>indexTree(node),
    /resource limit/
  );

  assert.throws(
    ()=>indexTree({
      ...root,
      children:Array(4).fill(leaf('P'))
    }),
    /resource limit/
  );
});
