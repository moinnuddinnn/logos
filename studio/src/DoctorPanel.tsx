import {useRef,useState} from 'react';

import {api,download} from './api';

type Profile='core'|'environment';

type Check={
  name:string;
  status:'PASS'|'PRESENT'|'SKIP'|'FAIL';
  detail:string;
  duration_ms:number;
};

type Report={
  schema:number;
  version:string;
  profile:Profile;
  ok:boolean;
  checks:Check[];
};

type Props={
  open:boolean;
  online:boolean;
  busy:boolean;
  onOpen:(open:boolean)=>void;
};

export function DoctorPanel({
  open,online,busy,onOpen
}:Props){

  const [profile,setProfile]=useState<Profile>('core');
  const [report,setReport]=useState<Report|null>(null);
  const [pending,setPending]=useState(false);
  const [error,setError]=useState('');

  const running=useRef(false);

  async function run(){

    if(running.current||!online||busy)return;

    running.current=true;

    setPending(true);
    setError('');
    setReport(null);

    try{

      const result=await api<Report>(
        'diagnostics',
        {
          method:'POST',
          headers:{'Content-Type':'application/json'},
          body:JSON.stringify({profile})
        }
      );

      setReport(result);

    }catch(e){

      setError(
        e instanceof Error?e.message:String(e)
      );

    }finally{

      running.current=false;
      setPending(false);
    }
  }

  function exportReport(){

    if(!report)return;

    download(
      'logos-doctor-report.json',
      JSON.stringify(report,null,2),
      'application/json'
    );
  }

  const failures=report?.checks.filter(
    check=>check.status==='FAIL'
  ).length??0;

  const passed=report?.checks.filter(
    check=>check.status==='PASS'
  ).length??0;

  return <details
    className="doctor-panel"
    data-testid="doctor-panel"
    open={open}
    onToggle={e=>onOpen(e.currentTarget.open)}
  >

    <summary>
      LOGOS Doctor — System diagnostics
    </summary>

    <div className="doctor-body">

      <div className="doctor-heading">

        <div>
          <h2>Mathematical environment diagnostics</h2>

          <p className="muted">
            Check verification kernels, runtime resources
            and local research infrastructure.
          </p>
        </div>

        <span className={
          online?'doctor-online':'doctor-offline'
        }>
          {online?'API ONLINE':'API OFFLINE'}
        </span>

      </div>

      <div className="doctor-controls">

        <label>

          Diagnostic profile

          <select
            disabled={pending}
            value={profile}
            onChange={e=>setProfile(
              e.target.value as Profile
            )}
          >

            <option value="core">
              Mathematical kernels
            </option>

            <option value="environment">
              Complete environment
            </option>

          </select>

        </label>

        <button
          disabled={!online||busy||pending}
          onClick={()=>void run()}
        >
          {pending?'Running diagnostics...':'Run diagnostics'}
        </button>

        <button
          disabled={!report||pending}
          onClick={exportReport}
        >
          Export diagnostic report
        </button>

      </div>

      {busy&&<p className="muted">
        Finish active mathematical proof searches
        before starting diagnostics.
      </p>}

      <p className="muted fine">
        Diagnostics do not modify your personal research
        database. Active Lean and Mathlib compilation
        checks remain available through the Doctor CLI.
      </p>

      {pending&&<p role="status" className="doctor-running">
        Checking mathematical environment...
      </p>}

      {error&&<p role="alert" className="error">
        {error}
      </p>}

      {report&&<>

        <div className="doctor-metrics">

          <div>
            <small>LOGOS VERSION</small>
            <strong>{report.version}</strong>
          </div>

          <div>
            <small>CHECKS PASSED</small>
            <strong>{passed}</strong>
          </div>

          <div>
            <small>ISSUES DETECTED</small>
            <strong>{failures}</strong>
          </div>

          <div>
            <small>DIAGNOSTIC PROFILE</small>
            <strong>
              {report.profile==='core'?'CORE':'ENVIRONMENT'}
            </strong>
          </div>

        </div>

        <p
          role="status"
          className={
            report.ok?'doctor-success':'doctor-failure'
          }
        >
          {report.ok
            ?'All executed diagnostics passed.'
            :'Environment issues detected.'}
        </p>

        <div className="doctor-table-wrap">

          <table aria-label="System diagnostic results">

            <thead>
              <tr>
                <th>Component</th>
                <th>Status</th>
                <th>Diagnostic result</th>
                <th>Duration</th>
              </tr>
            </thead>

            <tbody>

              {report.checks.map(check=>

                <tr key={check.name}>

                  <td>{check.name}</td>

                  <td>
                    <span className={
                      `doctor-status ${check.status.toLowerCase()}`
                    }>
                      {check.status}
                    </span>
                  </td>

                  <td>{check.detail}</td>

                  <td>{check.duration_ms} ms</td>

                </tr>
              )}

            </tbody>

          </table>

        </div>

        <p className="muted fine">
          PRESENT means detected but not functionally
          verified. SKIP means an optional check was
          unavailable or not performed.
        </p>

      </>}

    </div>

  </details>;
}
