import {useEffect,useState,type Ref} from 'react';

import {api} from './api';
import type {SnapshotSeed} from './documentDraft';

type Project={
  id:string;
  name:string;
};

type Snapshot={
  id:string;
  title:string;
  mode:string;
};

type Props={
  detailsRef?:Ref<HTMLDetailsElement>;
  online:boolean;
  revision:number;
  canOpen:boolean;
  onChanged:()=>void;
  onOpen:(snapshot:SnapshotSeed)=>void;
};

const BASE='workspace/projects';
const MAX_BYTES=32_000_000;
const PAGE_SIZE=20;

export function ProjectLibrary({
  online,revision,canOpen,onChanged,onOpen,detailsRef
}:Props){

  const [open,setOpen]=useState(false);
  const [projects,setProjects]=useState<Project[]>([]);
  const [project,setProject]=useState('');
  const [rows,setRows]=useState<Snapshot[]>([]);

  const [query,setQuery]=useState('');
  const [page,setPage]=useState(0);
  const [more,setMore]=useState(false);

  const [pending,setPending]=useState(false);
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

  },[open,online,revision]);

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
      items:Snapshot[];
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

  },[open,online,project,query,page,revision]);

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

  function importFile(file:File){

    void action(async()=>{

      if(file.size>MAX_BYTES)
        throw new Error('Project archive exceeds 32 MB limit.');

      const imported=await api<Project>(
        `${BASE}/import`,
        {
          method:'POST',
          headers:{'Content-Type':'application/json'},
          body:file
        }
      );

      setProjects(previous=>[
        ...previous.filter(p=>p.id!==imported.id),
        imported
      ]);

      setProject(imported.id);
      setQuery('');
      setPage(0);

      onChanged();

      setMessage('Mathematical project imported.');
    });
  }

  function exportFile(){

    void action(async()=>{

      if(!project)
        throw new Error('Select a mathematical project first.');

      const response=await fetch(
        `/api/${BASE}/${encodeURIComponent(project)}/export`,
        {cache:'no-store'}
      );

      if(!response.ok){

        const detail=await response.text();

        throw new Error(
          `Project export failed (HTTP ${response.status}): ${detail.slice(0,500)}`
        );
      }

      const contentType=response.headers.get('content-type')??'';

      if(!contentType.includes('application/json'))
        throw new Error('Export endpoint did not return a JSON archive.');

      const blob=await response.blob();

      if(blob.size===0)
        throw new Error('Exported project archive is empty.');

      const url=URL.createObjectURL(blob);
      const link=document.createElement('a');

      link.href=url;
      link.download=`logos-project-${project}.json`;
      link.style.display='none';

      document.body.appendChild(link);

      try{
        link.click();
      }finally{
        link.remove();
        setTimeout(()=>URL.revokeObjectURL(url),30000);
      }

      setMessage('Mathematical project exported.');
    });
  }

  function openSnapshot(id:string){

    void action(async()=>{

      const snapshot=await api<SnapshotSeed>(
        `${BASE}/${project}/snapshots/${id}`
      );

      onOpen(snapshot);
    });
  }

  return <details
    className="project-library"
    ref={detailsRef}
    onToggle={e=>setOpen(e.currentTarget.open)}
  >

    <summary>Mathematical project library</summary>

    <div className="library-body">

      <p className="muted">
        Browse persistent mathematical research and open
        saved problems in independent documents.
      </p>

      <fieldset disabled={!online||pending}>

        <div className="library-actions">

          <label>
            Import project archive

            <input
              type="file"
              accept=".json,application/json"
              onChange={e=>{

                const file=e.currentTarget.files?.[0];

                e.currentTarget.value='';

                if(file)importFile(file);
              }}
            />
          </label>

          <button
            disabled={!project}
            onClick={exportFile}
          >
            Export selected project
          </button>

          <button onClick={onChanged}>
            Refresh project library
          </button>

        </div>

        <div className="library-actions">

          <label>
            Library project

            <select
              value={project}
              onChange={e=>{
                setProject(e.target.value);
                setQuery('');
                setPage(0);
              }}
            >
              <option value="">Select project</option>

              {projects.map(p=>
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              )}

            </select>
          </label>

          <label>
            Search library snapshots

            <input
              value={query}
              maxLength={160}
              onChange={e=>{
                setQuery(e.target.value);
                setPage(0);
              }}
            />
          </label>

        </div>

        <div className="library-snapshots">

          {rows.map(row=>
            <article
              className="workspace-item"
              key={row.id}
            >
              <div>
                <strong>{row.title}</strong>
                <small>{row.mode.toUpperCase()}</small>
              </div>

              <button
                disabled={!canOpen}
                aria-label={
                  `Open ${row.title} in new document`
                }
                onClick={()=>openSnapshot(row.id)}
              >
                Open in new tab
              </button>

            </article>
          )}

          {project&&!rows.length&&
            <p className="muted">No matching snapshots.</p>
          }

        </div>

        {project&&<div className="workspace-pagination">

          <button
            disabled={page===0}
            onClick={()=>setPage(p=>p-1)}
          >
            Previous library page
          </button>

          <span>Page {page+1}</span>

          <button
            disabled={!more}
            onClick={()=>setPage(p=>p+1)}
          >
            Next library page
          </button>

        </div>}

        {!canOpen&&<p className="muted">
          Document limit reached. Close a document to open another.
        </p>}

      </fieldset>

      {error&&<p role="alert" className="error">
        {error}
      </p>}

      {message&&<p role="status" className="workspace-message">
        {message}
      </p>}

    </div>

  </details>;
}
