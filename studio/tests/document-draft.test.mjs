import test from 'node:test';
import assert from 'node:assert/strict';

import {
  problemKey,
  documentName
} from '../src/documentDraft.ts';

const p={
  goal:'P',
  mode:'prop',
  premises:['Q'],
  work:100
};

test('stable key ignores property order and empty premise fields',()=>{

  assert.equal(
    problemKey(p),

    problemKey({
      work:100,
      premises:['Q',' '],
      mode:'prop',
      goal:'P'
    })
  );
});

test('goal assumptions and search settings invalidate baseline',()=>{

  for(const change of [
    {goal:'R'},
    {premises:['R']},
    {work:200}
  ]){

    assert.notEqual(
      problemKey(p),
      problemKey({...p,...change})
    );
  }
});

test('premise order is preserved',()=>{

  assert.notEqual(
    problemKey({...p,premises:['P','Q']}),
    problemKey({...p,premises:['Q','P']})
  );
});

test('document name is bounded and trimmed',()=>{

  assert.equal(documentName('  Logic  '),'Logic');

  assert.equal(documentName(' '),null);

  assert.equal(documentName('x'.repeat(161)),null);
});
