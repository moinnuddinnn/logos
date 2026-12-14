import {useEffect,useRef,useState} from 'react';

import {
  api,
  download,
  type Job,
  type Problem,
  type Result
} from './api';

type Attempt={
  job_id:string;
  snapshot_id:string;
  status:string;
  historical_verified:boolean;
  lean:string;
  duration_ms:number;
  artifact_sha256:string|null;
  engine_version:string;
  created_at:string;
};
//...
type Detail=Attempt & {
  problem:Problem;
  result:Result;
};

type Props={
  project:string;
  snapshot:string;
  currentJobId?:string;
  onLoad:(problem:Problem,job?:Job)=>void;
};

export function ProofHistory({
  project,
  snapshot,
  currentJobId,
  onLoad
}:Props){

  const base=
    `workspace/projects/${project}/snapshots/${snapshot}/attempts`;

  const [rows,setRows]=useState<Attempt[]>([]);
  const [selected,setSelected]=useState<Detail|null>(null);

  const [pending,setPending]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');

  const [refresh,setRefresh]=useState(0);
  const [page,setPage]=useState(0);
  const [more,setMore]=useState(false);

  const actionRef=useRef<AbortController|null>(null);

  useEffect(()=>{
    return ()=>actionRef.current?.abort();
  },[]);

  useEffect(()=>{

    const controller=new AbortController();

    setRows([]);

    void api<{
      items:Attempt[];
      has_more:boolean
    }>(
      `${base}?offset=${page*20}&limit=20`,
      {signal:controller.signal}
    ).then(data=>{
      if(!controller.signal.aborted){
        setRows(data.items);
        setMore(data.has_more);
      }
    }).catch(e=>{
      if(!controller.signal.aborted)
        setError(String(e));
    });

    return ()=>controller.abort();

  },[base,page,refresh]);

  async function action(
    fn:(signal:AbortSignal)=>Promise<void>
  ){
    actionRef.current?.abort();

    const controller=new AbortController();

    actionRef.current=controller;

    setPending(true);
    setError('');
    setMessage('');

    try{
      await fn(controller.signal);
    }catch(e){
      if(!controller.signal.aborted)
        setError(e instanceof Error?e.message:String(e));
    }finally{
      if(!controller.signal.aborted)
        setPending(false);
    }
  }

  function archive(){

    if(!currentJobId)return;

    void action(async signal=>{

      await api<Attempt>(base,{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({job_id:currentJobId}),
        signal
      });

      if(signal.aborted)return;

      setPage(0);
      setRefresh(n=>n+1);
      setMessage('Proof attempt archived.');
    });
  }

  function inspect(id:string){

    void action(async signal=>{

      const item=await api<Detail>(
        `${base}/${id}`,{signal}
      );

      if(!signal.aborted)
        setSelected(item);
    });
  }

  function restore(){

    if(!selected)return;

    void action(async signal=>{

      const data=await api<{
        problem:Problem;
        job:Job;
      }>(
        `${base}/${selected.job_id}/reverify`,
        {method:'POST',signal}
      );

      if(signal.aborted)return;

      onLoad(data.problem,data.job);

      setMessage(
        'Historical certificate independently reverified.'
      );
    });
  }

  return <section className="history-panel">

    <h3>Mathematical proof history</h3>

    <p className="muted fine">
      Archive a completed job against its exact saved
      mathematical problem and search configuration.
    </p>

    <fieldset disabled={pending}>

      <button
        disabled={!currentJobId}
        onClick={archive}
      >
        Archive current attempt
      </button>

      <div className="history-list">

        {rows.map(row=>
          <article
            key={row.job_id}
            className="history-row"
          >

            <div>
              <strong>{row.status}</strong>

              <small>
                {row.duration_ms} ms ·
                {' '}LOGOS {row.engine_version}
              </small>
            </div>

            <button onClick={()=>inspect(row.job_id)}>
              Inspect attempt
            </button>

          </article>
        )}

        {!rows.length&&<p className="muted">
          No archived attempts on this page.
        </p>}

      </div>

      <div className="workspace-pagination">

        <button
          disabled={page===0}
          onClick={()=>setPage(n=>n-1)}
        >
          Previous attempts
        </button>

        <span>Page {page+1}</span>

        <button
          disabled={!more}
          onClick={()=>setPage(n=>n+1)}
        >
          Next attempts
        </button>

      </div>

      {selected&&<div className="history-detail">

        <h3>Historical verification report</h3>

        {selected.status==='IMPORTED'&&
          <p className="muted">
            Imported record. Original verification and timing
            claims are untrusted. Independently reverify the
            certificate before accepting it.
          </p>
        }

        <p>Status: {selected.status}</p>

        <p>
          Verified at archival:
          {' '}{selected.historical_verified?'YES':'NO'}
        </p>

        <p>Historical Lean: {selected.lean}</p>

        <p>Duration: {selected.duration_ms} ms</p>

        <p>Strategy: {selected.problem.strategy}</p>

        <p>Work budget: {selected.problem.work}</p>

        <p className="history-hash">
          SHA-256:
          {' '}{selected.artifact_sha256??'No proof artifact'}
        </p>

        <details>
          <summary>Historical engine output</summary>
          <pre>{selected.result.output}</pre>
        </details>

        {selected.result.certificate&&<>

          <button onClick={()=>download(
            'archived-proof.json',
            JSON.stringify(
              selected.result.certificate,null,2
            ),
            'application/json'
          )}>
            Export archived certificate
          </button>

          <button
            disabled={
              !selected.historical_verified &&
              selected.status!=='IMPORTED'
            }
            onClick={restore}
          >
            Reverify and restore proof
          </button>

        </>}

        {selected.result.source&&<button onClick={()=>download(
          'ArchivedProof.lean',
          selected.result.source??'',
          'text/plain'
        )}>
          Export archived Lean source
        </button>}

      </div>}

    </fieldset>

    {pending&&<p className="muted">
      Processing historical proof...
    </p>}

    {error&&<p className="error" role="alert">
      {error}
    </p>}

    {message&&<p className="workspace-message" role="status">
      {message}
    </p>}

  </section>;
}
