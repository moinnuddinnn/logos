import {useEffect,useImperativeHandle,useState,type Ref} from 'react';
import {api,type Job,type Problem} from './api';
import {ProofHistory} from './ProofHistory';
import type {SnapshotSeed} from './documentDraft';

type Project={
  id:string;
  name:string;
  created_at:string;
};

type Summary={
  id:string;
  title:string;
  mode:string;
  created_at:string;
};

type Snapshot={
  id:string;
  project_id:string;
  title:string;
  notes:string;
  problem:Problem;
  created_at:string;
};

export type WorkspaceCommands={
  requestSave:()=>void;
};

type Props={
  commandRef?:Ref<WorkspaceCommands>;
  problem:Problem;
  busy:boolean;
  online:boolean;
  valid:boolean;
  onLoad:(problem:Problem,job?:Job)=>void;
  currentJobId?:string;
  seed?:SnapshotSeed;
  revision:number;
  onChanged:()=>void;
  onSaved:(problem:Problem)=>void;
};

const BASE='workspace/projects';
const PAGE_SIZE=20;

function post<T>(path:string,body:unknown){
  return api<T>(path,{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify(body)
  });
}

export function WorkspacePanel({
  problem,busy,online,valid,onLoad,currentJobId,
  seed,revision,onChanged,onSaved,commandRef
}:Props){

  const [open,setOpen]=useState(Boolean(seed));
  const [projects,setProjects]=useState<Project[]>([]);
  const [project,setProject]=useState(seed?.project_id??'');
  const [historyId,setHistoryId]=useState('');

  const [projectName,setProjectName]=useState('');
  const [title,setTitle]=useState(seed?.title??'');
  const [notes,setNotes]=useState(seed?.notes??'');

  const [query,setQuery]=useState('');
  const [page,setPage]=useState(0);
  const [rows,setRows]=useState<Summary[]>([]);
  const [more,setMore]=useState(false);

  const [pending,setPending]=useState(false);
  const [refresh,setRefresh]=useState(0);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');

  function report(e:unknown){
    setError(e instanceof Error?e.message:String(e));
  }

  useEffect(()=>{
    if(!open||!online)return;

    const controller=new AbortController();

    void api<{items:Project[]}>(
      BASE,{signal:controller.signal}
    ).then(data=>{
      if(!controller.signal.aborted)
        setProjects(data.items);
    }).catch(e=>{
      if(!controller.signal.aborted)report(e);
    });

    return ()=>controller.abort();
  },[open,online,refresh,revision]);

  useEffect(()=>{
    setRows([]);
    setMore(false);

    if(!open||!online||!project)return;

    const controller=new AbortController();

    const params=new URLSearchParams({
      q:query,
      offset:String(page*PAGE_SIZE),
      limit:String(PAGE_SIZE)
    });

    void api<{
      items:Summary[];
      has_more:boolean;
    }>(
      `${BASE}/${project}/snapshots?${params}`,
      {signal:controller.signal}
    ).then(data=>{
      if(!controller.signal.aborted){
        setRows(data.items);
        setMore(data.has_more);
      }
    }).catch(e=>{
      if(!controller.signal.aborted)report(e);
    });

    return ()=>controller.abort();
  },[open,online,project,query,page,refresh,revision]);

  async function action(fn:()=>Promise<void>){
    setPending(true);
    setError('');
    setMessage('');

    try{
      await fn();
    }catch(e){
      report(e);
    }finally{
      setPending(false);
    }
  }

  function reload(){
    setRefresh(n=>n+1);
  }

  function createProject(){
    void action(async()=>{
      const item=await post<Project>(
        BASE,{name:projectName}
      );

      setProjects(old=>[...old,item]);
      setProject(item.id);
      setHistoryId('');
      setProjectName('');
      setQuery('');
      setPage(0);
      onChanged();
      setMessage('Project created.');
      reload();
    });
  }

  function save(){
    void action(async()=>{
      const saved=await post<Snapshot>(
        `${BASE}/${project}/snapshots`,
        {
          title,
          notes,
          problem:{
            ...problem,
            premises:problem.premises.filter(
              p=>p.trim()
            )
          }
        }
      );

      setQuery('');
      setPage(0);
      onSaved(saved.problem);
      onChanged();
      setMessage('Mathematical snapshot saved.');
      reload();
    });
  }

  useImperativeHandle(commandRef,()=>({

    requestSave(){

      if(busy||pending)return;

      setOpen(true);
      setError('');
      setMessage('');

      if(!online){
        setError('Connect the local API before saving.');
        return;
      }

      if(!valid){
        setError('Enter a valid mathematical problem before saving.');
        return;
      }

      if(!project||!title.trim()){
        setMessage(
          'Select a research project and enter a snapshot title before saving.'
        );
        return;
      }

      save();
    }

  }));

  function load(id:string){
    void action(async()=>{
      const item=await api<Snapshot>(
        `${BASE}/${project}/snapshots/${id}`
      );

      onLoad(item.problem);
      setTitle(item.title);
      setNotes(item.notes);
      setMessage('Mathematical snapshot restored.');
    });
  }

  function remove(id:string){
    if(!window.confirm('Delete this saved snapshot?'))
      return;

    void action(async()=>{
      await api<{deleted:boolean}>(
        `${BASE}/${project}/snapshots/${id}`,
        {method:'DELETE'}
      );

      setPage(0);
      if(historyId===id)setHistoryId('');
      onChanged();
      setMessage('Snapshot deleted.');
      reload();
    });
  }

  return <details
    className="card workspace-card"
    open={open}
    onToggle={e=>setOpen(e.currentTarget.open)}
  >

    <summary className="card-head">
      <strong>Research workspace</strong>
      <span className="tag">PERSISTENT STORAGE</span>
    </summary>

    <div className="workspace-body">

      {!online&&<p className="muted">
        Connect the local API to access saved research.
      </p>}

      <fieldset disabled={busy||pending||!online}>

        <div className="workspace-create">
          <label>
            New project name
            <input
              value={projectName}
              maxLength={120}
              placeholder="e.g. Number Theory"
              onChange={e=>setProjectName(e.target.value)}
            />
          </label>

          <button
            disabled={!projectName.trim()}
            onClick={createProject}
          >
            Create project
          </button>
        </div>

        <label className="workspace-field">
          Research project

          <select
            value={project}
            onChange={e=>{
              setProject(e.target.value);
              setHistoryId('');
              setQuery('');
              setPage(0);
            }}
          >
            <option value="">Select a project</option>

            {projects.map(p=>
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            )}
          </select>
        </label>

        {project&&<>

          <div className="divider"/>

          <label className="workspace-field">
            Snapshot title
            <input
              value={title}
              maxLength={160}
              onChange={e=>setTitle(e.target.value)}
            />
          </label>

          <label className="workspace-field">
            Research notes
            <textarea
              value={notes}
              maxLength={20000}
              rows={4}
              onChange={e=>setNotes(e.target.value)}
            />
          </label>

          <button
            className="workspace-save"
            disabled={!valid||!title.trim()}
            onClick={save}
          >
            Save theorem snapshot
          </button>

          <p className="muted fine">
            Saving a mathematical problem does not
            establish theoremhood.
          </p>

          <div className="divider"/>

          <label className="workspace-field">
            Search saved theorems
            <input
              value={query}
              maxLength={160}
              onChange={e=>{
                setQuery(e.target.value);
                setPage(0);
              }}
            />
          </label>

          <div className="workspace-list">
            {rows.map(row=>
              <article
                key={row.id}
                className="workspace-item"
              >
                <div>
                  <strong>{row.title}</strong>
                  <small>
                    {row.mode.toUpperCase()}
                  </small>
                </div>

                <button
                  aria-label={`Load ${row.title}`}
                  onClick={()=>load(row.id)}
                >
                  Load
                </button>

                <button
                  aria-label={`History ${row.title}`}
                  onClick={()=>setHistoryId(row.id)}
                >
                  History
                </button>

                <button
                  aria-label={`Delete ${row.title}`}
                  onClick={()=>remove(row.id)}
                >
                  Delete
                </button>
              </article>
            )}

            {!rows.length&&<p className="muted">
              No matching snapshots.
            </p>}
          </div>

          <div className="workspace-pagination">
            <button
              disabled={page===0}
              onClick={()=>setPage(p=>p-1)}
            >
              Previous
            </button>

            <span>Page {page+1}</span>

            <button
              disabled={!more}
              onClick={()=>setPage(p=>p+1)}
            >
              Next
            </button>
          </div>
        </>}

        {project&&historyId&&<>
          <button onClick={()=>setHistoryId('')}>
            Close proof history
          </button>

          <ProofHistory
            key={`${project}/${historyId}`}
            project={project}
            snapshot={historyId}
            currentJobId={currentJobId}
            onLoad={onLoad}
          />
        </>}

        <button onClick={reload}>
          Refresh workspace
        </button>

      </fieldset>

      {error&&<p role="alert" className="error">
        {error}
      </p>}

      {message&&<p
        role="status"
        className="workspace-message"
      >
        {message}
      </p>}

    </div>
  </details>;
}
