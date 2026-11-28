# Interactive theorem workspace (Block 21)

Run `logos workspace` from the project root. This local terminal REPL has no new
runtime dependencies. It retains your goal, ordered premises, search strategy,
model paths and limits in memory until you exit. It does not train a model or
change the trusted calculus. Existing CLI commands remain available.

## Automatic proving and certificates

First create a destination directory from your shell (`mkdir -p runs/workspace`).
At the `logos:prop>` prompt, enter the following (without the prompt prefix):

```text
new prop
goal Q
premise P -> Q
premise P
show
prove runs/workspace/mp.json
verify runs/workspace/mp.json
lean runs/workspace/mp.json
```

`prove` displays the original backend's proof or countermodel; an optional path
exports a certificate. `verify` requires that the certificate matches the current
goal AND ordered premises (or theory). `lean` first performs that same check and
then invokes Lean. A Lean failure is not silently treated as success. Lean must
be installed for this command; ordinary proving works without it.

Existing output filenames are rejected by the workspace; use a fresh filename.
The workspace is intended for one local operator, not concurrent filesystem
writers. The Mathlib mode saves Lean source rather than LOGOS certificates.

## Search strategies

`strategy` selects one of `symbolic`, `ann`, `uct`, `puct`, `ann-puct`, `rl-dfs`,
`rl-puct`. The last four include uniform PUCT, ANN PUCT, RL DFS and RL PUCT.
Set checkpoint paths with `set ann PATH` and `set rl PATH`. Defaults match the
Block 10 and 14 experiment paths. Learned strategies require NumPy and actual
compatible checkpoints; missing checkpoints produce a diagnostic, not a fallback
claim of neural search.

`set depth N`, `set work N`, `set simulations N`, `set seed N` change search
limits. The shared depth range is 0–16; work is 1–200000. A backend may impose
additional restrictions. Arithmetic uses the work budget; Mathlib uses its own
backend timeout. `new MODE` clears the goal and premises, resets the strategy
and retains configured paths and settings. Use `set query -` or `set ranker -`
to clear optional Mathlib query/ranker overrides.

## Manual deduction

```text
new prop
goal P -> P
manual
assume P
show
close
derive imp_intro --blocks 1
finish runs/workspace/manual.json
verify runs/workspace/manual.json
```

Use `derive RULE --refs 1 2 --blocks 3 5 --goal "FORMULA"` with only the
arguments required by the selected rule. `tools rules` lists the available
rules; `show` displays numbered lines, open scope and closed block IDs. Invalid
steps are rejected by the existing deduction builder. `finish` requires the
final root line to match the goal, with no open assumptions, and runs the
independent kernel. `abort` discards the unfinished deduction. Goal/premise
changes are blocked while a manual deduction is active.

`predict [FORMULA]` ranks immediate rule suggestions using the selected ANN.
During manual deduction it supplies only visible lines and accessible closed
blocks, plus scope depth. Predictions are not proof steps: the user must choose
references and invoke `derive`, which checks their validity.

## First-order logic, arithmetic and Mathlib

```text
new fol
goal Q(a)
premise forall x. (P(x) -> Q(x))
premise P(a)
prove
new pa
goal forall x. forall y. add(x,y)=add(y,x)
prove
new mathlib
set index runs/mathlib/nat.jsonl
search addition commutativity
set query Nat.add_comm
goal forall x. forall y. add(x,y)=add(y,x)
prove runs/workspace/AddComm.lean
```

The modes `pa` and `recursive` select the respective theory axiom sets. Those
modes and `mathlib` do not accept arbitrary premises. Mathlib requires a locally
installed library and an index; see [Mathlib integration](mathlib.md). Use
`tools mathlib-index ...` to create one. `search` only retrieves candidates;
`prove` invokes the existing Lean-backed prover and axiom audit. For exported
Mathlib source use `lake env lean PATH` from the shell, rather than `verify`.

## Benchmark reports and batch sessions

`report runs/benchmarks/fresh-report.json` shows a compact table of results from
a Block 20 report; it does not recompute or verify that experiment. The `tools`
command exposes a fixed set of additional existing LOGOS commands, for example
`tools fol-unify 'f(?x,a)' 'f(b,?y)'`. It does not invoke a shell. `help` lists
workspace commands. Quote paths with spaces; formulas supplied directly to
`goal`, `premise`, `assume`, `predict` and `search` need no surrounding quotes.

Run the supplied reproducible example from the shell:

```sh
logos workspace --script examples/workspace/demo.txt
```

Script mode stops at the first nonzero backend status or invalid command and
returns its exit code. Interactive mode reports errors and keeps the session
open. Blank lines and lines beginning with `#` are ignored. EOF or `quit` exits;
Ctrl-C interrupts the current command. Manual state is in memory only; save a
verified certificate before exiting if you wish to preserve the proof.

## Limitations

This is a terminal UI, not a desktop or browser GUI. It does not add theorem
search algorithms, train models, enable quantified neural reasoning, or claim
verification of the imported benchmark metrics. Manual deduction is available
only in propositional mode. Automatic proof search is bounded and can return
UNKNOWN. The original proof kernels and Lean verification remain the authorities.
