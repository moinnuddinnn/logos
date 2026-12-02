import test from 'node:test';
import assert from 'node:assert/strict';

import {
  searchCommands,
  moveSelection,
  shortcutFor,
  mathematicalSymbols
} from '../src/commands.ts';

const command=(id,label,disabled=false)=>({
  id,label,disabled,run(){}
});

const items=[
  command('a','Prove theorem'),
  command('b','Save theorem',true),
  command('c','Export certificate')
];

const key=(key,overrides={})=>({
  key,
  ctrlKey:false,
  altKey:false,
  shiftKey:false,
  metaKey:false,
  repeat:false,
  isComposing:false,
  ...overrides
});

test('case insensitive multiword search and aliases',()=>{

  assert.deepEqual(
    searchCommands(items,'THEOREM prove')
      .map(x=>x.id),
    ['a']
  );

  assert.equal(
    searchCommands(
      mathematicalSymbols('prop'),
      'conditional'
    )[0].text,
    '→'
  );
});

test('keyboard selection wraps and skips disabled entries',()=>{

  assert.equal(moveSelection(items,'a',1),'c');
  assert.equal(moveSelection(items,'c',1),'a');
  assert.equal(moveSelection(items,'a',-1),'c');

  assert.equal(
    moveSelection([items[1]],'',1),
    ''
  );
});

test('shortcut matching requires exact modifiers',()=>{

  assert.equal(
    shortcutFor(key('P',{
      ctrlKey:true,shiftKey:true
    })),
    'palette'
  );

  assert.equal(
    shortcutFor(key('M',{
      ctrlKey:true,shiftKey:true
    })),
    'symbols'
  );

  assert.equal(
    shortcutFor(key('Enter',{ctrlKey:true})),
    'prove'
  );

  assert.equal(
    shortcutFor(key('s',{ctrlKey:true})),
    'save'
  );

  assert.equal(
    shortcutFor(key('n',{
      ctrlKey:true,altKey:true
    })),
    'new'
  );

  assert.equal(
    shortcutFor(key('4',{altKey:true})),
    'tab-4'
  );

  assert.equal(
    shortcutFor(key('s',{
      ctrlKey:true,shiftKey:true
    })),
    null
  );
});

test('composition repeated keys and unrelated shortcuts are ignored',()=>{

  assert.equal(
    shortcutFor(key('s',{
      ctrlKey:true,isComposing:true
    })),
    null
  );

  assert.equal(
    shortcutFor(key('s',{
      ctrlKey:true,repeat:true
    })),
    null
  );

  assert.equal(
    shortcutFor(key('s',{metaKey:true})),
    null
  );

  assert.equal(
    shortcutFor(key('5',{altKey:true})),
    null
  );
});

test('symbol palettes respect mathematical mode',()=>{

  const prop=mathematicalSymbols('prop');

  assert.ok(
    !prop.some(x=>x.text.includes('∀'))
  );

  assert.ok(
    mathematicalSymbols('fol')
      .some(x=>x.text==='∀ x, P(x)')
  );

  assert.ok(
    mathematicalSymbols('pa')
      .some(x=>x.text==='∀ x, x = x')
  );

  assert.ok(
    !mathematicalSymbols('recursive')
      .some(x=>x.text==='Prime(x)')
  );

  assert.ok(
    mathematicalSymbols('mathlib')
      .some(x=>x.text==='Prime(x)')
  );
});
