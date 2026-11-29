import test from 'node:test';
import assert from 'node:assert/strict';

import {
  vocabulary,
  visibleBinders,
  suggestions,
  offsetToUtf16
} from '../src/mathLanguage.ts';

test('propositional vocabulary excludes quantifier and arithmetic suggestions',()=>{
  const labels=vocabulary('prop').map(x=>x.label);

  assert.ok(labels.includes('implies'));
  assert.ok(!labels.includes('forall'));
  assert.ok(!labels.includes('add'));
});

test('quantifier snippets are appropriate for the selected theory',()=>{
  assert.equal(
    vocabulary('fol').find(x=>x.label==='forall').insertText,
    '∀ ${1:x}, ${0:P(x)}'
  );

  assert.equal(
    vocabulary('pa').find(x=>x.label==='forall').insertText,
    '∀ ${1:x}, ${0:x = x}'
  );
});

test('Mathlib vocabulary is restricted to Mathlib mode',()=>{
  assert.ok(
    vocabulary('mathlib').some(x=>x.label==='Prime')
  );

  assert.ok(
    !vocabulary('pa').some(x=>x.label==='Prime')
  );
});

test('grouped and nested quantifier scopes',()=>{
  assert.deepEqual(
    visibleBinders('∀ x y, ∃ z, R('),
    ['z','x','y']
  );

  assert.deepEqual(
    visibleBinders('∀ x, (∃ y, P(y)) ∧ Q('),
    ['x']
  );

  assert.deepEqual(
    visibleBinders('(∀ x, P(x)) → Q('),
    []
  );
});

test('shadowing does not duplicate a binder',()=>{
  assert.deepEqual(
    visibleBinders('∀ x y, ∃ x, R('),
    ['x','y']
  );
});

test('incomplete and malformed binder declarations are conservative',()=>{
  assert.deepEqual(
    visibleBinders('∀ x x, P('),
    []
  );

  assert.deepEqual(
    visibleBinders('forall x'),
    []
  );

  assert.deepEqual(
    visibleBinders(') ∀ x, P('),
    []
  );
});

test('bound variable suggestions precede matching vocabulary',()=>{
  const items=suggestions('fol','∀ add x, P(');

  assert.equal(items[0].label,'add');
  assert.equal(items[0].insertText,'add');

  assert.equal(
    items.filter(x=>x.label==='add').length,
    1
  );
});

test('free variable prefix does not offer keyword snippets',()=>{
  assert.deepEqual(
    suggestions('fol','∀ x, P(?').map(x=>x.label),
    ['x']
  );
});

test('Python character offsets become UTF-16 offsets',()=>{
  assert.equal(
    offsetToUtf16('P😀Q',2),
    3
  );

  assert.equal(
    offsetToUtf16('∀ x',20),
    3
  );
});
