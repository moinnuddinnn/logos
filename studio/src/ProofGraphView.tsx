import {useMemo,useState} from 'react';

import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  MarkerType,
  Position,
  type Node,
  type Edge
} from '@xyflow/react';

import '@xyflow/react/dist/style.css';

import {
  buildGraph,
  layoutGraph,
  dependencies
} from './proofGraph';

import {
  download,
  type Certificate
} from './api';

import {ruleLabel} from './gentzen';
import {ruleInfo} from './fitch';

type Props={
  certificate:Certificate;
  rendered?:Record<string,string>;
};

const CANVAS_LIMIT=250;

function shorten(text:string){
  const chars=Array.from(text);
  return chars.length>76
    ? chars.slice(0,73).join('')+'…'
    : text;
}

export function ProofGraphView({
  certificate,
  rendered
}:Props){

  const graph=useMemo(
    ()=>buildGraph(certificate,rendered),
    [certificate,rendered]
  );

  const positions=useMemo(
    ()=>layoutGraph(graph),
    [graph]
  );

  const [selected,setSelected]=useState(
    graph.nodes.find(n=>n.goal)?.id ??
    graph.nodes[0]?.id ??
    ''
  );

  const [highlight,setHighlight]=useState(false);

  const active=useMemo(
    ()=>highlight
      ? dependencies(graph,selected)
      : new Set<string>(),
    [graph,selected,highlight]
  );

  const inspected=graph.nodes.find(
    n=>n.id===selected
  );

  const label=(rule:string)=>
    certificate.lines
      ? ruleInfo(rule)[0]
      : ruleLabel(rule);

  const nodes:Node[]=graph.nodes.length<=CANVAS_LIMIT
    ? graph.nodes.map(n=>({

      id:n.id,

      position:positions.get(n.id)!,

      data:{
        label:`${n.id} · ${label(n.rule)}\n${shorten(n.formula)}`
      },

      className:'nopan',

      sourcePosition:Position.Bottom,
      targetPosition:Position.Top,

      draggable:false,
      connectable:false,
      deletable:false,

      selected:n.id===selected,

      ariaLabel:`Proof node ${n.id}: ${n.formula}`,

      style:{
        width:240,
        minHeight:84,
        whiteSpace:'pre-line',
        overflowWrap:'anywhere',
        background:n.goal?'#28483f':'#1b2938',
        color:'#e4e9f2',

        border:n.id===selected
          ? '2px solid #9de6d5'
          : active.has(n.id)
            ? '2px solid #80ddca'
            : '1px solid #50647a',

        borderRadius:8,

        opacity:highlight&&!active.has(n.id)
          ? 0.28
          : 1,

        fontSize:14,
        padding:10
      }

    }))
    : [];

  const edges:Edge[]=graph.nodes.length<=CANVAS_LIMIT
    ? graph.edges.map(e=>{

      const emphasized=
        highlight &&
        active.has(e.source) &&
        active.has(e.target);

      const color=e.kind==='block'
        ? '#c5a3ef'
        : emphasized
          ? '#80ddca'
          : '#70869d';

      return {

        id:e.id,
        source:e.source,
        target:e.target,

        type:'smoothstep',

        label:e.kind==='block'
          ? `Block ${e.label}`
          : e.kind==='premise'
            ? e.label
            : undefined,

        deletable:false,
        selectable:false,

        markerEnd:{
          type:MarkerType.ArrowClosed,
          color
        },

        style:{
          stroke:color,
          strokeWidth:emphasized?2.5:1.5,

          strokeDasharray:e.kind==='block'
            ? '6 4'
            : undefined,

          opacity:highlight&&!emphasized
            ? 0.25
            : 1
        },

        labelStyle:{
          fill:'#d4dfeb',
          fontSize:11
        },

        labelBgStyle:{
          fill:'#171e2a'
        }
      };

    })
    : [];

  const incoming=graph.edges.filter(
    e=>e.target===selected
  );

  const outgoing=graph.edges.filter(
    e=>e.source===selected
  );

  function exportGraph(){

    download(
      'logos-proof-graph.json',

      JSON.stringify({
        schema:'logos-proof-graph-v1',
        certificateSchema:certificate.schema,
        goal:certificate.goal,
        nodes:graph.nodes,
        edges:graph.edges
      },null,2),

      'application/json'
    );
  }

  return <div className="proof-graph">

    <div className="graph-toolbar">

      <div>
        <strong>Mathematical dependency graph</strong>

        <small>
          {graph.nodes.length} nodes ·
          {' '}{graph.edges.length} edges
        </small>
      </div>

      <button onClick={exportGraph}>
        Export graph JSON
      </button>

    </div>

    <div className="graph-options">

      <label>
        <input
          type="checkbox"
          checked={highlight}
          onChange={e=>setHighlight(e.target.checked)}
        />
        Highlight dependencies
      </label>

      <label>
        Inspect node

        <select
          aria-label="Inspect graph node"
          value={selected}
          onChange={e=>setSelected(e.target.value)}
        >
          {graph.nodes.map(n=>
            <option key={n.id} value={n.id}>
              {n.id} · {label(n.rule)}
            </option>
          )}
        </select>

      </label>

      <button onClick={()=>{
        const goal=graph.nodes.find(n=>n.goal);
        if(goal)setSelected(goal.id);
      }}>
        Select goal
      </button>

    </div>

    {graph.nodes.length>CANVAS_LIMIT

      ? <div className="graph-notice">
          This proof exceeds the {CANVAS_LIMIT}-node
          interactive canvas limit.
          The complete graph remains available for export.
          Use the derivation view to explore the proof.
        </div>

      : <div
          className="graph-canvas"
          data-testid="proof-graph-canvas"
        >

          <ReactFlow
            nodes={nodes}
            edges={edges}

            onNodeClick={(_,node)=>setSelected(node.id)}

            fitView
            fitViewOptions={{padding:0.18}}
            minZoom={0.05}
            maxZoom={2.5}

            colorMode="dark"

            nodesDraggable={false}
            nodesConnectable={false}
            edgesReconnectable={false}
            deleteKeyCode={null}

            panOnDrag
            zoomOnScroll
            zoomOnPinch

            onlyRenderVisibleElements

          >

            <Background gap={24}/>

            <MiniMap
              pannable
              zoomable
              nodeColor="#688f93"
              maskColor="#101722aa"
            />

            <Controls showInteractive={false}/>

          </ReactFlow>

        </div>
    }

    <div className="graph-legend">
      <span>Solid edge: inference dependency</span>
      <span>Dashed edge: discharged subproof</span>
      <span>Green node: proof goal</span>
    </div>

    {inspected&&<section className="graph-inspector">

      <h3>Mathematical node inspector</h3>

      <p data-testid="graph-selected">
        Node {inspected.id} · {label(inspected.rule)}
      </p>

      <div
        className="graph-formula"
        data-testid="graph-formula"
      >
        {inspected.formula}
      </div>

      <p className="muted">
        Internal rule: {inspected.rule}
      </p>

      <p className="muted">
        Canonical: {inspected.canonical}
      </p>

      {inspected.detail.map((text,i)=>
        <p key={i}>{text}</p>
      )}

      <div className="graph-dependency-list">

        <strong>
          Incoming dependencies ({incoming.length})
        </strong>

        {incoming.map(e=>
          <button
            key={e.id}
            onClick={()=>setSelected(e.source)}
          >
            {e.source}
            {e.kind==='block'
              ? ` · Block ${e.label}`
              : ''}
          </button>
        )}

      </div>

      <div className="graph-dependency-list">

        <strong>
          Used by ({outgoing.length})
        </strong>

        {outgoing.map(e=>
          <button
            key={e.id}
            onClick={()=>setSelected(e.target)}
          >
            {e.target}
          </button>
        )}

      </div>

      {highlight&&<p className="muted">
        {active.size} highlighted node(s), including
        the selected occurrence.
      </p>}

    </section>}

  </div>;
}
