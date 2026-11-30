import {useMemo,useRef,useState} from 'react';

import {download} from './api';

import {
  fitchRows,
  fitchText,
  ruleInfo,
  type FitchLine,
  type ClosedBlock,
  type Citation
} from './fitch';

type Props={
  lines:FitchLine[];
  subproofs:ClosedBlock[];
  rendered?:Record<string,string>;
};

export function FitchProof({
  lines,
  subproofs,
  rendered
}:Props) {

  const rows=useMemo(
    ()=>fitchRows(lines,subproofs,rendered),
    [lines,subproofs,rendered]
  );

  const root=useRef<HTMLDivElement>(null);

  const [selection,setSelection]=useState<Citation|null>(null);
  const [help,setHelp]=useState<string|null>(null);

  function select(citation:Citation) {
    setSelection(citation);

    root.current?.querySelector(
      `[data-line="${citation.start}"]`
    )?.scrollIntoView({
      block:'nearest',
      inline:'nearest'
    });
  }

  const explanation=help ? ruleInfo(help) : null;

  return <div className="fitch" ref={root}>

    <div className="fitch-toolbar">
      <div>
        <strong>Natural deduction</strong>
        <small>Fitch-style derivation · {rows.length} lines</small>
      </div>

      <button onClick={()=>download(
        'logos-fitch-proof.txt',
        fitchText(rows),
        'text/plain;charset=utf-8'
      )}>
        Export Fitch proof
      </button>
    </div>

    <div className="fitch-table"
      role="table"
      aria-label="Fitch natural deduction">

      <div className="fitch-head" role="row">
        <span role="columnheader">No.</span>
        <span role="columnheader">Formula</span>
        <span role="columnheader">Justification</span>
      </div>

      {rows.map(row=>{
        const selected=selection!==null &&
          row.number>=selection.start &&
          row.number<=selection.end;

        const [label,description]=ruleInfo(row.rule);

        return <div
          key={row.number}
          role="row"
          data-line={row.number}
          data-rule={row.rule}
          className={
            'fitch-row'+(selected?' highlighted':'')
          }
        >
          <div role="cell" className="fitch-number">
            <button
              aria-label={`Select line ${row.number}`}
              onClick={()=>select({
                kind:'line',
                start:row.number,
                end:row.number,
                label:String(row.number)
              })}
            >
              {row.number}
            </button>
          </div>

          <div role="cell" className="fitch-formula">

            {row.rails.map(rail=><span
              key={rail.id}
              aria-hidden="true"
              data-scope={rail.id}
              className={[
                'fitch-rail',
                rail.opens?'opens':'',
                rail.closes?'closes':''
              ].join(' ')}
            />)}

            <span
              className="fitch-expression"
              title={row.canonical}
            >
              {row.formula}
            </span>
          </div>

          <div role="cell" className="fitch-justification">
            <button
              className="fitch-rule"
              title={description}
              onClick={()=>setHelp(row.rule)}
            >
              {label}
            </button>

            {row.citations.map((citation,i)=><button
              key={i}
              className="fitch-reference"
              aria-label={
                citation.kind==='block'
                  ? `Subproof ${citation.label}`
                  : `Reference line ${citation.start}`
              }
              onClick={()=>select(citation)}
            >
              {citation.label}
            </button>)}
          </div>
        </div>;
      })}
    </div>

    <div className="fitch-info">

      {selection && <div className="fitch-selection">
        <span>
          {selection.kind==='block'?'Subproof':'Line'}
          {' '}{selection.label} selected
        </span>

        <button onClick={()=>setSelection(null)}>
          Clear selection
        </button>
      </div>}

      {explanation && <div className="fitch-explanation">
        <strong>{explanation[0]}</strong>
        <p>{explanation[1]}</p>

        <button onClick={()=>setHelp(null)}>
          Close explanation
        </button>
      </div>}

      {!selection&&!explanation&&<p className="muted">
        Select an inference rule for an explanation,
        or a citation to highlight its proof dependency.
      </p>}

    </div>
  </div>;
}
