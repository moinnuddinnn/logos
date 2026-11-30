import test from 'node:test';
import assert from 'node:assert/strict';

import {
  fitchRows,
  fitchText,
  ruleInfo
} from '../src/fitch.ts';

const line=(number,formula,rule,scope=[],refs=[],blocks=[])=>({
  number,formula,rule,scope,refs,blocks
});

const lines=[
  line(1,'P','assume',[1]),
  line(2,'Q','assume',[1,2]),
  line(3,'P','reit',[1,2],[1]),
  line(4,'(Q -> P)','imp_intro',[1],[],[2]),
  line(5,'(P -> (Q -> P))','imp_intro',[],[],[1]),
];

const blocks=[
  {assumption:2,conclusion:3},
  {assumption:1,conclusion:4}
];

test('nested scope rails use actual assumption IDs and endpoints',()=>{
  const rows=fitchRows(lines,blocks);

  assert.deepEqual(rows[1].rails,[
    {id:1,opens:false,closes:false},
    {id:2,opens:true,closes:false}
  ]);

  assert.equal(rows[2].rails[1].closes,true);
  assert.equal(rows[3].rails[0].closes,true);
  assert.deepEqual(rows[4].rails,[]);
});

test('line references and discharge ranges remain distinct',()=>{
  const rows=fitchRows(lines,blocks);

  assert.deepEqual(rows[2].citations,[
    {kind:'line',start:1,end:1,label:'1'}
  ]);

  assert.deepEqual(rows[3].citations,[
    {kind:'block',start:2,end:3,label:'2–3'}
  ]);

  assert.equal(rows[4].citations[0].label,'1–4');
});

test('single-line assumption block both opens and closes',()=>{
  const rows=fitchRows([
    line(1,'P','assume',[1]),
    line(2,'(P -> P)','imp_intro',[],[],[1])
  ],[
    {assumption:1,conclusion:1}
  ]);

  assert.deepEqual(rows[0].rails,[
    {id:1,opens:true,closes:true}
  ]);

  assert.match(fitchText(rows),/▣ P/);
  assert.match(fitchText(rows),/→I 1–1/);
});

test('case elimination preserves direct and both block citations',()=>{
  const rows=fitchRows([
    line(8,'R','or_elim',[],[1],[2,5])
  ],[
    {assumption:2,conclusion:4},
    {assumption:5,conclusion:7}
  ]);

  assert.deepEqual(
    rows[0].citations.map(c=>c.label),
    ['1','2–4','5–7']
  );
});

test('display sidecar and export do not change certificate data',()=>{
  const original=JSON.stringify({lines,blocks});

  const rows=fitchRows(lines,blocks,{
    '(Q -> P)':'Q → P'
  });

  assert.equal(rows[3].formula,'Q → P');
  assert.equal(rows[3].canonical,'(Q -> P)');

  assert.match(
    fitchText(rows),
    /Q → P    →I 2–3/
  );

  assert.equal(
    JSON.stringify({lines,blocks}),
    original
  );
});

test('missing subproof does not invent a range',()=>{
  assert.throws(
    ()=>fitchRows(lines,[]),
    /Missing subproof/
  );
});

test('rule descriptions preserve all known rule names',()=>{
  assert.equal(ruleInfo('imp_elim')[0],'→E');
  assert.equal(ruleInfo('iff_right')[0],'↔E₂');
  assert.equal(ruleInfo('unknown')[0],'unknown');
  assert.equal(ruleInfo('constructor')[0],'constructor');
});
