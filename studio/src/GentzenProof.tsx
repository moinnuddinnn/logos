import {useMemo,useState} from 'react';

import {download} from './api';

import {
  indexTree,
  ruleLabel,
  metadata,
  shownFormula,
  treeText,
  type Entry,
  type TreeNode
} from './gentzen';

type Props={
  proof:TreeNode;
  rendered?:Record<string,string>;
};

type InferenceProps={
  entry:Entry;
  entries:ReadonlyMap<string,Entry>;
  rendered?:Record<string,string>;
  remaining:number;
  selected:string;
  onSelect:(id:string)=>void;
  onFocus:(id:string)=>void;
};

function Inference({
  entry,
  entries,
  rendered,
  remaining,
  selected,
  onSelect,
  onFocus
}:InferenceProps){

  const hidden=remaining===0 && entry.children.length>0;

  return <div
    className="gentzen-inference"
    data-node={entry.id}
    data-rule={entry.node.rule}
  >

    {entry.note&&
      <div className="gentzen-branch-note">
        {entry.note}
      </div>
    }

    {entry.children.length>0&&
      <div className="gentzen-premises">

        {hidden
          ? <button
              className="gentzen-hidden"
              onClick={()=>onFocus(entry.id)}
            >
              Explore {entry.children.length} premise branch(es)
            </button>
          : entry.children.map(id=><Inference
              key={id}
              entry={entries.get(id)!}
              entries={entries}
              rendered={rendered}
              remaining={remaining-1}
              selected={selected}
              onSelect={onSelect}
              onFocus={onFocus}
            />)
        }

      </div>
    }

    <div className={
      'gentzen-conclusion'+
      (entry.children.length?' inference-bar':'')+
      (selected===entry.id?' selected':'')
    }>

      <button
        className="gentzen-formula"
        title={entry.node.formula}
        aria-label={`Select proof node ${entry.id}`}
        onClick={()=>onSelect(entry.id)}
      >
        {shownFormula(entry.node,rendered)}
      </button>

      <button
        className="gentzen-rule"
        title={entry.node.rule}
        aria-label={`Inspect ${entry.node.rule} at ${entry.id}`}
        onClick={()=>onSelect(entry.id)}
      >
        {ruleLabel(entry.node.rule)}
      </button>

    </div>
  </div>;
}

export function GentzenProof({proof,rendered}:Props){

  const entries=useMemo(
    ()=>indexTree(proof),
    [proof]
  );

  const [focus,setFocus]=useState('1');
  const [selected,setSelected]=useState('1');
  const [depth,setDepth]=useState(2);

  const current=entries.get(focus)!;
  const inspected=entries.get(selected)!;

  function focusNode(id:string){
    setFocus(id);
    setSelected(id);
  }

  return <div className="gentzen">

    <div className="gentzen-toolbar">
      <div>
        <strong>Gentzen-style derivation</strong>
        <small>{entries.size} inference nodes</small>
      </div>

      <button onClick={()=>download(
        'logos-proof-tree.txt',
        treeText(entries,rendered),
        'text/plain;charset=utf-8'
      )}>
        Export proof tree
      </button>
    </div>

    <div className="gentzen-controls">

      <button
        disabled={focus==='1'}
        onClick={()=>focusNode('1')}
      >
        Root
      </button>

      <button
        disabled={!current.parent}
        onClick={()=>{
          if(current.parent)focusNode(current.parent);
        }}
      >
        Parent
      </button>

      <label>
        Display depth
        <select
          value={depth}
          onChange={e=>setDepth(Number(e.target.value))}
        >
          {[1,2,3,4,5].map(n=>
            <option key={n} value={n}>{n}</option>
          )}
        </select>
      </label>

      <span className="muted">
        Subtree {focus}
      </span>

    </div>

    <div className="gentzen-viewport"
      aria-label="Gentzen proof tree"
      data-testid="gentzen-tree"
    >

      <Inference
        entry={current}
        entries={entries}
        rendered={rendered}
        remaining={depth}
        selected={selected}
        onSelect={setSelected}
        onFocus={focusNode}
      />

    </div>

    <section className="gentzen-inspector">

      <h3>Inference inspector</h3>

      <p data-testid="gentzen-selected">
        Node {selected} · {ruleLabel(inspected.node.rule)}
      </p>

      <div className="gentzen-inspected-formula">
        {shownFormula(inspected.node,rendered)}
      </div>

      <p className="muted">
        Internal rule: {inspected.node.rule}
      </p>

      {inspected.note&&<p>{inspected.note}</p>}

      {metadata(inspected.node).map((text,i)=>
        <p className="gentzen-metadata" key={i}>{text}</p>
      )}

      <div className="gentzen-navigation">

        <button
          disabled={selected===focus}
          onClick={()=>focusNode(selected)}
        >
          Focus selected subtree
        </button>

        {inspected.children.map((id,i)=>
          <button
            key={id}
            onClick={()=>focusNode(id)}
          >
            Premise {i+1}
          </button>
        )}

      </div>

    </section>
  </div>;
}
