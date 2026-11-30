import test from 'node:test';
import assert from 'node:assert/strict';

import {
  DEFAULT_LAYOUT,
  INITIAL_DOCUMENTS,
  MAX_DOCUMENTS,
  addDocument,
  selectDocument,
  closeDocument,
  parseLayout,
  width
} from '../src/ideLayout.ts';

test('invalid preferences fall back safely',()=>{

  for(const raw of [null,'broken','null','42'])
    assert.deepEqual(parseLayout(raw),DEFAULT_LAYOUT);
});

test('width bounds and stored visibility',()=>{

  assert.deepEqual(
    parseLayout(
      '{"left":1,"right":9000,"explorer":false,"inspector":"false"}'
    ),
    {
      left:180,
      right:360,
      explorer:false,
      inspector:true
    }
  );

  assert.equal(width(225.6),226);
});

test('document IDs remain stable and unique after close',()=>{

  let s=addDocument(INITIAL_DOCUMENTS);

  s=closeDocument(s,2);
  s=addDocument(s);

  assert.deepEqual(s.ids,[1,3]);
  assert.equal(s.active,3);
});

test('limit and last-document protection',()=>{

  let s=INITIAL_DOCUMENTS;

  assert.equal(closeDocument(s,1),s);

  for(let i=0;i<10;i++)
    s=addDocument(s);

  assert.equal(s.ids.length,MAX_DOCUMENTS);
  assert.equal(addDocument(s),s);
});

test('closing active chooses adjacent tab; inactive keeps selection',()=>{

  let s=addDocument(addDocument(INITIAL_DOCUMENTS));

  s=selectDocument(s,2);
  s=closeDocument(s,2);

  assert.equal(s.active,3);

  s=closeDocument(s,1);

  assert.equal(s.active,3);
  assert.equal(selectDocument(s,999),s);
});
