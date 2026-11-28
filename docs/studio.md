# LOGOS Studio — Block 22

A local-first browser IDE for the existing LOGOS core. React, TypeScript, Vite,
Monaco and KaTeX provide the user interface. FastAPI exposes a bounded job API.
The UI is not a new proof kernel, and there is no external AI service.

## Installation and start (Ubuntu)

Keep the existing `.venv`, Lean, Mathlib, datasets and checkpoints. Node 22.12+
is required. At the repository root:

```sh
source .venv/bin/activate
python -m pip install -e '.[dev,ann,studio]'
(cd studio && npm install && npm run build)
bash scripts/studio.sh
```

Open http://127.0.0.1:5173 in a local browser. The server is on port 8000 and Vite
proxies `/api`. Both bind to loopback. The built preview uses the same proxy:
run the API separately, then `cd studio && npm run preview`. Do not expose these
servers on a LAN or the internet: authentication and multi-user isolation are not implemented.

## What works

* Propositional, first-order, PA, recursive and Mathlib modes.
* Seven propositional search strategies; default supervised and RL checkpoint paths.
* Monaco syntax highlighting, debounced parser diagnostics and KaTeX notation preview.
  Preview is gated on successful validation, which does not establish provability.
* Premise editing, search budget controls, proof lines and collapsible proof trees.
* Asynchronous job polling, structured status, readable diagnostics, raw output tab and JSON/Lean download.
* Optional external Lean verification for LOGOS certificates; Mathlib checks Lean
  and the axiom audit as part of its normal proof operation.

Mathlib uses `runs/mathlib/nat.jsonl` when available, otherwise the small bundled
example index. Presence checks do not confirm toolchain health. Browser jobs are
not persisted: save proof artifacts before stopping the server. Changing a problem
clears the displayed result. The mathematical syntax is the existing LOGOS syntax,
not arbitrary LaTeX or Lean. Manual deduction, full graph visualization, training,
SQLite persistence, cancellation and Tauri packaging are subsequent milestones.

## API

`GET /api/health` checks local artifact presence. `POST /api/jobs` accepts mode,
goal, premises, strategy, depth, work, simulations, seed and lean, plus optional
query, candidates and library_timeout for Mathlib. `POST /api/validate` checks
the same input without running search. `GET
/api/jobs/{id}` polls state and returns the result once done. The process executes
fixed CLI arguments, never shell input; output paths are temporary. A maximum of
2 jobs execute concurrently, 8 are active, and 24 records are retained in memory.
Ordinary child commands have a 90-second timeout. Mathlib has a configurable
30–180 second internal budget (default 120), plus 15 seconds for outer process overhead. On Ubuntu a timed-out process group is
terminated. The work limits are not operating-system memory limits. Successful
internal certificates are separately checked against the requested goal and premises
(or the requested arithmetic theory). A failed optional Lean check is displayed
separately from the internal verification result. Only the local user is trusted.

## Tests

```sh
python -m pytest -q tests/test_studio_api.py
cd studio
npm run build
npx playwright install --with-deps chromium
npm run test:e2e
```

The initial authoring environment could run Python tests but had no npm registry
access or Lean executable. The actual browser test, TypeScript type check, dependency
resolution and Vite build need local/CI execution. Commit the generated package-lock.json.

## Troubleshooting first-order and Mathlib input

Use `forall x. P(x)`, including the period. Enter only the conclusion in Goal;
put each assumption in its own Premise field. For the Prime two example, a
parsed exact-formula hint suggests `Nat.prime_two` when the query is blank.
You can override the query, candidate count and time budget in the inspector.
The hint is not a proof: the indexed lemma must still be checked by Lean and
pass the axiom audit. Other goals still use lexical retrieval by default.
An invalid input is distinct from UNKNOWN (no proof found) and COUNTERMODEL.
