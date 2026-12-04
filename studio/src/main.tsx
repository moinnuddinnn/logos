import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { createRoot } from 'react-dom/client';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import { FormulaEditor, type FormulaEditorCommands } from './editor';
import {CommandPalette} from './CommandPalette';
import {DoctorPanel} from './DoctorPanel';
import {
  mathematicalSymbols,
  shortcutFor,
  type Command,
  type PaletteKind
} from './commands';
import { FitchProof } from './FitchProof';
import { GentzenProof } from './GentzenProof';
import { ProofGraphView } from './ProofGraphView';
import {
  WorkspacePanel,
  type WorkspaceCommands
} from './WorkspacePanel';
import {ProjectLibrary} from './ProjectLibrary';
import {
  problemKey,
  documentName,
  type SnapshotSeed
} from './documentDraft';
import { PanelSeparator } from './PanelSeparator';
import {
  DEFAULT_LAYOUT,
  INITIAL_DOCUMENTS,
  MAX_DOCUMENTS,
  LAYOUT_KEY,
  addDocument,
  selectDocument,
  closeDocument,
  parseLayout,
  type Layout,
  type Side
} from './ideLayout';
import { ApiError, api, download, submit, validate, type Health, type Job, type Mode, type Problem, type ProofNode, type RenderedFormula, type Strategy } from './api';
import './style.css';
const modes: {id:Mode;name:string;caption:string}[]=[{id:'prop',name:'Propositional logic',caption:'Natural deduction'},{id:'fol',name:'First-order logic',caption:'Quantifiers & equality'},{id:'pa',name:'Peano arithmetic',caption:'Induction & rewriting'},{id:'recursive',name:'Recursive arithmetic',caption:'Without induction'},{id:'mathlib',name:'Mathlib',caption:'Lean library search'}];
const examples: {name:string;mode:Mode;goal:string;premises?:string[]}[]=[{name:'Conjunction commutativity',mode:'prop',goal:'(P & Q) -> (Q & P)'},{name:'Excluded middle',mode:'prop',goal:'P | !P'},{name:'Modus ponens',mode:'prop',goal:'Q',premises:['P -> Q','P']},{name:'Quantified implication',mode:'fol',goal:'Q(a)',premises:['forall x. (P(x) -> Q(x))','P(a)']},{name:'Quantified commutativity',mode:'fol',goal:'(∀ x, (P(x) ∧ Q(x))) → (∀ x, (Q(x) ∧ P(x)))'},{name:'Addition commutativity',mode:'pa',goal:'∀ x y, x+y=y+x'},{name:'Numerical addition',mode:'pa',goal:'2 + 2 = 4'},{name:'Prime two',mode:'mathlib',goal:'Prime(2)'}];
const strategies:Strategy[]=['symbolic','ann','uct','puct','ann-puct','rl-dfs','rl-puct'];
const initial:Problem={mode:'prop',goal:examples[0].goal,premises:[],strategy:'symbolic',depth:8,work:10000,simulations:128,seed:42,lean:false,query:'',library_timeout:120,candidates:5};
function MathPreview({formula,rendered}:{formula:string;rendered:RenderedFormula|null}){
 if(!rendered)return <div className="math" data-testid="math-preview">{formula}</div>;

 return <div className="math"
  data-testid="math-preview"
  aria-label={rendered.unicode}
  dangerouslySetInnerHTML={{
   __html:katex.renderToString(rendered.latex,{
    throwOnError:false,
    trust:false,
    strict:'ignore'
   })
  }}/>;
}

function displayFormula(formula:string,rendered?:Record<string,string>){
 return rendered && Object.hasOwn(rendered,formula)
  ? rendered[formula]
  : formula;
}

function LibraryResult({output,verified}:{output:string;verified:boolean}){
 try{const data=JSON.parse(output) as {lemma?:string;axioms?:string[];attempts?:{name:string;error:string}[]};return <div className="library-result"><h3>{verified?'Lean verified this theorem':'No checked proof found'}</h3>{data.lemma&&<p>Selected lemma: <code>{data.lemma}</code></p>}{verified&&<p>Axiom audit: {data.axioms?.join(', ')||'No axioms reported'}</p>}{!verified&&<p>Try a specific lemma name or increase the Mathlib time budget. UNKNOWN is not a disproof.</p>}{data.attempts?.map((a,i)=><details key={i}><summary>{a.name} — {a.error.includes('timed out')?'Timed out':'Rejected'}</summary><pre>{a.error}</pre></details>)}</div>;}catch{return <pre>{output}</pre>;}
}
function Tree({node,level=0,rendered}:{node:ProofNode;level?:number;rendered?:Record<string,string>}){return <details className="tree" open={level<2||undefined}><summary><span className="rule">{node.rule}</span> <span title={node.formula}>{displayFormula(node.formula,rendered)}</span> {node.term&&<small> · {node.term}</small>}</summary>{node.children.map((child,i)=><Tree key={i} node={child} level={level+1} rendered={rendered}/>)}</details>;}
type DocumentProps={
  health:Health|null;
  layout:Layout;
  onResize:(side:Side,value:number)=>void;
  onBusy:(busy:boolean)=>void;
  seed?:SnapshotSeed;
  revision:number;
  onChanged:()=>void;
  onDirty:(dirty:boolean)=>void;
  active:boolean;
  palette:PaletteKind|null;
  onPalette:(kind:PaletteKind|null)=>void;
  appCommands:Command[];
};

function DocumentStudio({
  health,layout,onResize,onBusy,seed,revision,onChanged,onDirty,
  active,palette,onPalette,appCommands
}:DocumentProps){
 const [problem,setProblem]=useState<Problem>(
   ()=>seed?.problem??initial
 );
 const [baseline,setBaseline]=useState<string|null>(
   ()=>seed?problemKey(seed.problem):null
 );
 const dirty=baseline!==problemKey(problem);

 useEffect(()=>{
   onDirty(dirty);
 },[dirty,onDirty]);
 const busyRef=useRef(false);
 const editorCommands=useRef<FormulaEditorCommands>(null);
 const workspaceCommands=useRef<WorkspaceCommands>(null);
 const [commandNotice,setCommandNotice]=useState('');
 const [preview,setPreview]=useState<RenderedFormula|null>(null);const [job,setJob]=useState<Job|null>(null);const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [diagnostic,setDiagnostic]=useState('');const [validation,setValidation]=useState<'pending'|'valid'|'invalid'|'offline'>('pending');const [tab,setTab]=useState<'proof'|'output'|'certificate'>('proof');

 useEffect(()=>{const controller=new AbortController();setValidation('pending');setPreview(null);setDiagnostic('');if(!health){setValidation('offline');setDiagnostic('LOGOS API is offline. Check the Studio startup terminal.');return ()=>controller.abort();}if(!problem.goal.trim()){setValidation('invalid');return ()=>controller.abort();}const timer=setTimeout(()=>{void validate({...problem,premises:problem.premises.filter(v=>v.trim())},controller.signal).then(v=>{
  if(!controller.signal.aborted){
   setPreview(v.rendered);
   setValidation('valid');
  }
 }).catch(e=>{if(!controller.signal.aborted){setDiagnostic(e instanceof Error?e.message:String(e));setValidation(e instanceof ApiError&&e.status===422?'invalid':'offline');}});},300);return ()=>{clearTimeout(timer);controller.abort();};},[problem,health?.status]);
 function change<K extends keyof Problem>(key:K,value:Problem[K]){setValidation('pending');setProblem(p=>({...p,[key]:value}));setJob(null);setError('');}
 function choose(mode:Mode,goal='',premises:string[]=[]){setValidation('pending');setProblem(p=>({...p,mode,goal,premises,strategy:'symbolic',query:''}));setJob(null);setError('');}
 async function run(){
 if(busyRef.current||!health||validation!=='valid')return;busyRef.current=true;setBusy(true);onBusy(true);setJob(null);setError('');setTab('proof');try{const {id}=await submit({...problem,premises:problem.premises.filter(v=>v.trim())});for(;;){const current=await api<Job>('jobs/'+id);setJob(current);if(current.state==='done')break;await new Promise(resolve=>setTimeout(resolve,500));}}catch(e){setError(e instanceof Error?e.message:String(e));}finally{busyRef.current=false;setBusy(false);onBusy(false);}}
 const result=job?.result;const certificate=result?.certificate;
 const [treeView,setTreeView]=useState<'gentzen'|'compact'>('gentzen');
 const [graphView,setGraphView]=useState(false);

 function insertSymbol(text:string){

   if(busyRef.current)return;

   const inserted=editorCommands.current?.insert(text);

   setCommandNotice(
     inserted?'':'The mathematical editor is not ready. Try again.'
   );
 }

 const commands:Command[]=[

   {
     id:'prove',
     label:'Prove current theorem',
     keywords:'search proof reason',
     shortcut:'Ctrl+Enter',
     disabled:busy||!health||validation!=='valid',
     run:()=>void run()
   },

   {
     id:'save',
     label:'Save mathematical snapshot',
     keywords:'storage project persist',
     shortcut:'Ctrl+S',
     disabled:busy||!health,
     run:()=>workspaceCommands.current?.requestSave()
   },

   {
     id:'symbols',
     label:'Open mathematical symbol palette',
     keywords:'insert quantifier operator',
     shortcut:'Ctrl+Shift+M',
     disabled:busy,
     run:()=>onPalette('symbols')
   },

   {
     id:'graph',
     label:'Toggle proof graph',
     keywords:'visualization derivation',
     disabled:!result?.verified||
       !(certificate?.lines||certificate?.proof),
     run:()=>{
       setTab('proof');
       setGraphView(previous=>!previous);
     }
   },

   {
     id:'export',
     label:'Export mathematical certificate',
     keywords:'download json proof',
     disabled:!certificate,
     run:()=>{
       if(certificate)
         download(
           'logos-proof.json',
           JSON.stringify(certificate,null,2),
           'application/json'
         );
     }
   },

   {
     id:'output',
     label:'Show mathematical engine output',
     disabled:!result,
     run:()=>setTab('output')
   },

   ...appCommands
 ];

 const symbols:Command[]=mathematicalSymbols(problem.mode)
   .map((entry,index)=>({
     id:'symbol-'+index,
     label:entry.label,
     keywords:entry.keywords+' '+entry.text,
     disabled:busy,
     run:()=>insertSymbol(entry.text)
   }));

 useEffect(()=>{

   if(!active)return;

   function handle(event:KeyboardEvent){

     if(palette)return;

     const id=shortcutFor(event);

     if(!id)return;

     event.preventDefault();
     event.stopPropagation();

     if(id==='palette'){
       onPalette('commands');
       return;
     }

     const command=commands.find(
       item=>item.id===id
     );

     if(command&&!command.disabled)
       command.run();
   }

   window.addEventListener('keydown',handle,true);

   return ()=>window.removeEventListener(
     'keydown',handle,true
   );
 });
 return <div
  className={
    'layout ide-layout'+
    (!layout.explorer?' explorer-hidden':'')+
    (!layout.inspector?' inspector-hidden':'')
  }
  style={{
    '--left-panel':layout.left+'px',
    '--right-panel':layout.right+'px'
  } as CSSProperties}
 >
 <aside className="ide-explorer"><p className="eyebrow">WORKSPACE</p>{modes.map(m=><button disabled={busy} key={m.id} className={'nav '+(problem.mode===m.id?'active':'')} onClick={()=>choose(m.id)}><span className="nav-icon">{m.id==='prop'?'⊢':m.id==='fol'?'∀':m.id==='mathlib'?'▤':'ℕ'}</span><span>{m.name}<small>{m.caption}</small></span></button>)}<p className="eyebrow spaced">EXAMPLE THEOREMS</p>{examples.map(e=><button disabled={busy} className="example" key={e.name} onClick={()=>choose(e.mode,e.goal,e.premises??[])}>{e.name}<span>↗</span></button>)}<div className="sidebar-foot">LOCAL WORKSPACE<br/><small>Proofs stay on this machine.</small></div></aside>
 <PanelSeparator
   side="left"
   value={layout.left}
   visible={layout.explorer}
   onResize={value=>onResize('left',value)}
 />
 <main><div className="title"><div><p className="eyebrow">THEOREM STUDIO / {problem.mode.toUpperCase()}</p><h1>Construct a proof.</h1><p>Write a goal, choose a calculus, and let LOGOS search for a derivation.</p></div><button className="primary" disabled={busy||!health||validation!=='valid'} onClick={()=>void run()}>{busy?'Searching…':'▶  Prove theorem'}</button></div>
 {active&&palette&&
    <CommandPalette
      key={palette}
      kind={palette}
      commands={palette==='symbols'?symbols:commands}
      onDismiss={()=>onPalette(null)}
    />
 }

 {commandNotice&&
   <p className="command-notice" role="status">
     {commandNotice}
   </p>
 }

 <WorkspacePanel
    commandRef={workspaceCommands}
    seed={seed}
    revision={revision}
    onChanged={onChanged}
    onSaved={saved=>setBaseline(problemKey(saved))}
    problem={problem}
    busy={busy}
    online={health?.status==='ok'}
    valid={validation==='valid'}
    currentJobId={job?.state==='done'&&!job.id.startsWith('archive-')
      ?job.id:undefined}
    onLoad={(saved,restored)=>{
      if(busyRef.current)
        throw new Error('Wait for the current proof search to finish.');

      setProblem(saved);
      setBaseline(problemKey(saved));
      setValidation('pending');
      setPreview(null);
      setDiagnostic('');
      setError('');
      setJob(restored??null);
      setTab('proof');
    }}
  />
 <fieldset disabled={busy}><section className="card"><div className="card-head"><h2>Theorem goal</h2><span className="tag">INTELLIGENT MATH EDITOR</span></div><FormulaEditor commandRef={editorCommands} mode={problem.mode} diagnostic={diagnostic.startsWith('Goal:')?diagnostic:''} readOnly={busy} value={problem.goal} onChange={v=>{if(!busy)change('goal',v)}}/>{validation==='valid'?<MathPreview formula={problem.goal} rendered={preview}/>:<div className="math muted">{validation==='pending'?'Checking mathematical syntax…':validation==='offline'?'Waiting for the LOGOS API.':'Preview unavailable until input is valid.'}</div>}{diagnostic&&<p role="alert" className="diagnostic">{diagnostic}</p>}<p className="syntax-hint">{problem.mode==='prop'?'Enter one conclusion; put assumptions below.':'Quantifiers: ∀ x y, R(x,y) · Arithmetic: 2+2=4, x*y=y*x. Enter one conclusion only.'}</p><div className="symbols">{mathematicalSymbols(problem.mode)
      .filter(item=>Array.from(item.text).length===1)
      .map(item=><button
        key={item.text}
        title={item.label}
        onClick={()=>insertSymbol(item.text)}
      >{item.text}</button>)}</div></section>
 {['prop','fol'].includes(problem.mode)&&<section className="card premises"><div className="card-head"><h2>Premises <span className="count">{problem.premises.length}</span></h2><button className="ghost" onClick={()=>change('premises',[...problem.premises,''])} disabled={problem.premises.length>=32}>+ Add premise</button></div>{problem.premises.length===0&&<p className="muted">No assumptions. Search for an unconditional theorem.</p>}{problem.premises.map((p,i)=><div className="premise" key={i}><span>{i+1}</span><input aria-label={'Premise '+(i+1)} value={p} onChange={e=>change('premises',problem.premises.map((x,j)=>j===i?e.target.value:x))}/><button aria-label={'Remove premise '+(i+1)} onClick={()=>change('premises',problem.premises.filter((_,j)=>j!==i))}>×</button></div>)}</section>}</fieldset>
 <section className="card results"><div className="card-head"><h2>Derivation</h2><span className={'badge '+(result?.verified?'success':'')}>{result?.status??job?.state.toUpperCase()??(validation==='offline'?'API OFFLINE':validation==='invalid'&&problem.goal.trim()?'INVALID INPUT':'READY')}</span></div><div className="tabs">{(['proof','output','certificate'] as const).map(t=><button className={tab===t?'selected':''} key={t} onClick={()=>setTab(t)}>{t}</button>)}</div>{error&&<pre className="error" role="alert">{error}</pre>}{!result&&!error&&<div className="empty"><span>⊢</span><h3>{busy?'Exploring proof states':'No derivation yet'}</h3><p>{busy?'The engine is running in a separate process.':'Your verified proof will appear here.'}</p></div>}{result&&tab==='proof'&&<div className="proof">{result.verified&&certificate&&
 (certificate.lines||certificate.proof)&&
 <div className="gentzen-controls">

  <button
   aria-pressed={!graphView}
   onClick={()=>setGraphView(false)}
  >
   Derivation view
  </button>

  <button
   aria-pressed={graphView}
   onClick={()=>setGraphView(true)}
  >
   Graph view
  </button>

 </div>
}

{result.verified&&certificate&&graphView&&
 (certificate.lines||certificate.proof)&&
 <ProofGraphView
  key={job?.id}
  certificate={certificate}
  rendered={result.rendered}
 />
}

{!graphView&&result.verified&&certificate?.lines&&
  <FitchProof
    key={job?.id}
    lines={certificate.lines}
    subproofs={certificate.subproofs??[]}
    rendered={result.rendered}
  />
}{!graphView&&result.verified&&certificate?.proof&&<>
  <div className="gentzen-controls">
    <button
      aria-pressed={treeView==='gentzen'}
      onClick={()=>setTreeView('gentzen')}
    >Gentzen view</button>

    <button
      aria-pressed={treeView==='compact'}
      onClick={()=>setTreeView('compact')}
    >Compact view</button>
  </div>

  {treeView==='gentzen'
    ? <GentzenProof
        key={job?.id}
        proof={certificate.proof}
        rendered={result.rendered}
      />
    : <Tree
        node={certificate.proof}
        rendered={result.rendered}
      />
  }
</>} {problem.mode==='mathlib'?<LibraryResult output={result.output} verified={result.verified}/>:!certificate&&!result.source&&<pre>{result.output}</pre>}</div>}{result&&tab==='output'&&<pre>{result.output}</pre>}{result&&tab==='certificate'&&<pre>{certificate?JSON.stringify(certificate,null,2):result.source??'No proof artifact.'}</pre>}</section></main>
 <PanelSeparator
   side="right"
   value={layout.right}
   visible={layout.inspector}
   onResize={value=>onResize('right',value)}
 />
 <aside className="inspector"><p className="eyebrow">SEARCH INSPECTOR</p><fieldset disabled={busy}><label>Search strategy<select value={problem.strategy} disabled={problem.mode!=='prop'} onChange={e=>change('strategy',e.target.value as Strategy)}>{strategies.map(s=><option key={s} value={s} disabled={(s.startsWith('ann')&&!health?.ann)||(s.startsWith('rl')&&!health?.rl)}>{s}</option>)}</select></label>{(problem.mode==='prop'?(['depth','work','simulations','seed'] as const):problem.mode==='fol'?(['depth','work'] as const):problem.mode==='mathlib'?([] as const):(['work'] as const)).map(k=><label key={k}>{k==='work'?'Work budget':k}<input type="number" min={k==='depth'||k==='seed'?0:1} max={{depth:16,work:200000,simulations:1000,seed:4294967295}[k]} value={problem[k]} onChange={e=>change(k,Number(e.target.value))}/></label>)}{problem.mode==='mathlib'?<><label>Lemma name or search query<input value={problem.query} placeholder="e.g. Nat.prime_two" onChange={e=>change('query',e.target.value)}/></label><label>Candidate limit<input type="number" min={1} max={10} value={problem.candidates} onChange={e=>change('candidates',Number(e.target.value))}/></label><label>Time budget (seconds)<input type="number" min={30} max={180} value={problem.library_timeout} onChange={e=>change('library_timeout',Number(e.target.value))}/></label><p className="muted fine">Mathlib always checks proofs with Lean. Prime two uses a known lemma hint when the query is empty.</p></>:<label className="check"><input type="checkbox" checked={problem.lean} onChange={e=>change('lean',e.target.checked)}/> Also verify with Lean</label>}</fieldset><div className="divider"/><p className="eyebrow">VERIFICATION</p><div className="checkrow">Proof verified <b>{result?.verified?'YES':'—'}</b></div><div className="checkrow">Lean kernel <b>{result?.lean??'—'}</b></div><div className="checkrow">Job status <b>{job?.state??'idle'}</b></div>{result?.certificate&&<button className="download" onClick={()=>download('logos-proof.json',JSON.stringify(result.certificate,null,2),'application/json')}>↓ Export certificate</button>}{result?.source&&<button className="download" onClick={()=>download('LogosProof.lean',result.source??'','text/plain')}>↓ Export Lean source</button>}<div className="divider"/><p className="eyebrow">ENVIRONMENT</p>{([['ANN checkpoint',health?.ann],['RL checkpoint',health?.rl],['Lean executable',health?.lean],['Mathlib index',health?.mathlib_index]] as const).map(([label,ready])=><div className="checkrow" key={label}>{label}<span className={ready?'ok':'muted'}>{!health?'Unknown (offline)':ready?'Present':'Not detected'}</span></div>)}<p className="muted fine">Presence checks are not proof of toolchain health. Missing Mathlib index uses the demonstration index.</p></aside></div>
}

function App(){

  const [documents,setDocuments]=useState<
    typeof INITIAL_DOCUMENTS & {
      names:Record<number,string>;
      seeds:Record<number,SnapshotSeed>;
    }
  >({
    ...INITIAL_DOCUMENTS,
    names:{},
    seeds:{}
  });

  const [revision,setRevision]=useState(0);

  const [palette,setPalette]=useState<PaletteKind|null>(null);

  const [doctorOpen,setDoctorOpen]=useState(false);

  const libraryRef=useRef<HTMLDetailsElement>(null);

  const [dirtyDocuments,setDirtyDocuments]=useState<
    Record<number,boolean>
  >({});

  function refreshLibrary(){
    setRevision(n=>n+1);
  }

  function openSnapshot(snapshot:SnapshotSeed){

    setDocuments(previous=>{

      if(previous.ids.length>=MAX_DOCUMENTS)
        return previous;

      const next=addDocument(previous);

      return {
        ...previous,
        ...next,
        names:{
          ...previous.names,
          [next.active]:snapshot.title
        },
        seeds:{
          ...previous.seeds,
          [next.active]:snapshot
        }
      };
    });
  }

  function rename(){

    const id=documents.active;

    const value=window.prompt(
      'Document name',
      documents.names[id]??`Document ${id}`
    );

    if(value===null)return;

    const name=documentName(value);

    if(!name){
      window.alert('Enter a document name of 1–160 characters.');
      return;
    }

    setDocuments(previous=>({
      ...previous,
      names:{...previous.names,[id]:name}
    }));
  }

  const [health,setHealth]=useState<Health|null>(null);

  const [busyDocuments,setBusyDocuments]=useState<
    Record<number,boolean>
  >({});

  const [layout,setLayout]=useState<Layout>(()=>{
    try{
      return parseLayout(localStorage.getItem(LAYOUT_KEY));
    }catch{
      return {...DEFAULT_LAYOUT};
    }
  });

 useEffect(()=>{let alive=true;const check=()=>api<Health>('health').then(v=>{if(alive)setHealth(v)}).catch(()=>{if(alive)setHealth(null)});void check();const timer=setInterval(check,5000);return()=>{alive=false;clearInterval(timer)}},[]);

  useEffect(()=>{
    try{
      localStorage.setItem(LAYOUT_KEY,JSON.stringify(layout));
    }catch{
      // Storage restrictions must not prevent IDE usage.
    }
  },[layout]);

  function resize(side:Side,value:number){
    setLayout(previous=>({...previous,[side]:value}));
  }

  function close(id:number){

    if(busyDocuments[id]||documents.ids.length===1)
      return;

    if(!window.confirm(
      'Close this mathematical document? Unsaved work will be lost.'
    ))
      return;

    setDocuments(previous=>{

      const next=closeDocument(previous,id);

      if(next===previous)return previous;

      const names={...previous.names};
      const seeds={...previous.seeds};

      delete names[id];
      delete seeds[id];

      return {...next,names,seeds};
    });

    setDirtyDocuments(previous=>{
      const next={...previous};
      delete next[id];
      return next;
    });

    setBusyDocuments(previous=>{
      const next={...previous};
      delete next[id];
      return next;
    });
  }

  const appCommands:Command[]=[

    {
      id:'doctor',
      label:'Open LOGOS Doctor',
      keywords:'system diagnostics environment health kernel',
      run:()=>setDoctorOpen(true)
    },

    {
      id:'new',
      label:'New mathematical document',
      shortcut:'Ctrl+Alt+N',
      disabled:documents.ids.length>=MAX_DOCUMENTS,
      run:()=>setDocuments(p=>({...p,...addDocument(p)}))
    },

    {
      id:'rename',
      label:'Rename active document',
      run:rename
    },

    {
      id:'library',
      label:'Open mathematical project library',
      keywords:'saved research projects',
      run:()=>{
        if(libraryRef.current){
          libraryRef.current.open=true;
          libraryRef.current.scrollIntoView({
            block:'nearest'
          });
        }
      }
    },

    {
      id:'explorer',
      label:'Toggle explorer panel',
      run:()=>setLayout(p=>({
        ...p,explorer:!p.explorer
      }))
    },

    {
      id:'inspector',
      label:'Toggle inspector panel',
      run:()=>setLayout(p=>({
        ...p,inspector:!p.inspector
      }))
    },

    {
      id:'layout',
      label:'Reset IDE layout',
      run:()=>setLayout({...DEFAULT_LAYOUT})
    },

    ...documents.ids.map((id,index)=>({
      id:'tab-'+(index+1),
      label:'Switch to '+(
        documents.names[id]??`Document ${id}`
      ),
      shortcut:'Alt+'+(index+1),
      disabled:documents.active===id,
      run:()=>setDocuments(p=>({
        ...p,...selectDocument(p,id)
      }))
    }))
  ];

  return <div className="shell">

    <header>

      <div className="brand">
        <b>λ</b>
        <div>
          LOGOS <span>STUDIO</span>
          <small>NEURO-SYMBOLIC REASONING</small>
        </div>
      </div>

      <div className="header-right">
        <span className={'dot '+(health?'green':'')}/>

        {health?'Local engine connected':'Connecting to engine'}

        <span className="version">v0.3.0</span>
      </div>

    </header>

    <div className="ide-toolbar">

      <button onClick={()=>setPalette('commands')}>
        Command palette
      </button>

      <button onClick={()=>setPalette('symbols')}>
        Mathematical symbols
      </button>

      <button
        aria-pressed={doctorOpen}
        onClick={()=>setDoctorOpen(value=>!value)}
      >
        LOGOS Doctor
      </button>

      <button
        aria-pressed={layout.explorer}
        onClick={()=>setLayout(p=>({
          ...p,explorer:!p.explorer
        }))}
      >
        {layout.explorer?'Hide explorer':'Show explorer'}
      </button>

      <button
        aria-pressed={layout.inspector}
        onClick={()=>setLayout(p=>({
          ...p,inspector:!p.inspector
        }))}
      >
        {layout.inspector?'Hide inspector':'Show inspector'}
      </button>

      <button onClick={()=>setLayout({...DEFAULT_LAYOUT})}>
        Reset layout
      </button>

      <button onClick={rename}>
        Rename active document
      </button>

      <span className="muted">
        {documents.ids.length}/{MAX_DOCUMENTS} documents
      </span>

    </div>

    <DoctorPanel
      open={doctorOpen}
      online={health?.status==='ok'}
      busy={Object.values(busyDocuments).some(Boolean)}
      onOpen={setDoctorOpen}
    />

    <ProjectLibrary
      detailsRef={libraryRef}
      online={health?.status==='ok'}
      revision={revision}
      canOpen={documents.ids.length<MAX_DOCUMENTS}
      onChanged={refreshLibrary}
      onOpen={openSnapshot}
    />

    <nav className="document-tabs" aria-label="Mathematical documents">

      {documents.ids.map(id=>
        <div
          key={id}
          className={
            'document-tab'+
            (documents.active===id?' active':'')
          }
        >

          <button
            aria-pressed={documents.active===id}
            aria-label={
              (documents.names[id]??`Document ${id}`)+
              (busyDocuments[id]?' · Searching':'')
            }
            data-testid={`document-tab-${id}`}
            data-unsaved={dirtyDocuments[id]!==false}
            title={
              dirtyDocuments[id]!==false
                ? 'Unsaved mathematical problem'
                : 'Matches saved mathematical problem'
            }
            onClick={()=>setDocuments(p=>({
              ...p,...selectDocument(p,id)
            }))}
          >
            {documents.names[id]??`Document ${id}`}

            {dirtyDocuments[id]!==false&&
              <span className="draft-dot" aria-hidden="true"> ●</span>
            }

            {busyDocuments[id]?' · Searching':''}
          </button>

          <button
            className="document-close"
            aria-label={`Close Document ${id}`}
            disabled={
              documents.ids.length===1||
              Boolean(busyDocuments[id])
            }
            onClick={()=>close(id)}
          >
            ×
          </button>

        </div>
      )}

      <button
        className="new-document"
        disabled={documents.ids.length>=MAX_DOCUMENTS}
        onClick={()=>setDocuments(p=>({
          ...p,...addDocument(p)
        }))}
      >
        + New document
      </button>

    </nav>

    {documents.ids.map(id=>
      <section
        key={id}
        className="document-pane"
        data-document={id}
        hidden={documents.active!==id}
      >
        <DocumentStudio
          active={documents.active===id}
          palette={documents.active===id?palette:null}
          onPalette={setPalette}
          appCommands={appCommands}
          seed={documents.seeds[id]}
          revision={revision}
          onChanged={refreshLibrary}
          onDirty={dirty=>setDirtyDocuments(previous=>
            previous[id]===dirty
              ? previous
              : {...previous,[id]:dirty}
          )}
          health={health}
          layout={layout}
          onResize={resize}
          onBusy={busy=>setBusyDocuments(p=>({
            ...p,[id]:busy
          }))}
        />
      </section>
    )}

    <footer>
      <span>
        <span className={'dot '+(health?'green':'')}/>
        {' '}{health?'LOCAL API ONLINE':'API OFFLINE'}
      </span>

      <span>Classical logic · Independently checked proofs</span>

      <span>LOGOS STUDIO / BLOCK 34B</span>
    </footer>

  </div>;
}

createRoot(document.getElementById('root')!).render(<App/>);
