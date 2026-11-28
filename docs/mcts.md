# Monte Carlo theorem search

Block 13 adds a separate bounded Monte Carlo tree search backend. The existing
`prove` command and its symbolic/ANN ordering remain unchanged.

## Running

```sh
logos mcts-prove 'P | !P' --strategy uct
logos mcts-prove 'P | !P' --model runs/ann-v1/model.npz \
  --certificate /tmp/mcts-proof.json --stats /tmp/mcts-stats.json
logos verify /tmp/mcts-proof.json --goal 'P | !P' --theorem
logos mcts-benchmark datasets/generated/v1 --model runs/ann-v1/model.npz --count 500 --max-states 10000
```

## Tree semantics

Nodes identify decision histories, not merely formulas. Each simulation replays
its choices from the original premises. The shared forward-saturation engine
handles deterministic steps and reconstructs scoped assumptions. Every child
obligation of an AND-style action must succeed; success on just one is insufficient.
The tree expands at most one edge per simulation; remaining choices are sampled
from uniform or smoothed neural priors. The complete plan is materialized into a
natural deduction proof and checked independently before reward 1 is backed up.
Failure within the depth bound receives 0. Interrupted simulations do not update
visit or reward counts. No proof is returned if verification fails or is interrupted.

For visited actions UCT uses `Q + c sqrt(log(N)/n)` and PUCT uses
`Q + c P sqrt(N)/(1+n)`. Both prioritize unvisited actions (PUCT in descending
prior order). Neural scores are normalized over available actions with a fixed
25% uniform mixture to prevent near-zero exploration probabilities. No action
is pruned by neural score. All-zero scores become uniform. The model scores rule
types, not action-specific source formulas. UCT requires no model.

The default budgets are 256 simulations, 12 recursive branching depth, 50,000
symbolic work units, 2,000 proof lines, and 12 atoms for the optional semantic
precheck. Search work is shared across all simulations, including replay. The
semantic precheck and certificate checking have separate limits and are not
counted as symbolic work. Wall-clock measurements include these stages but not
initial checkpoint loading or dataset auditing. Root stats are diagnostic, not
calibrated success probabilities. Tree node count includes newly allocated child
nodes, even if not expanded. This is not a transposition DAG; replay may duplicate
work. A finite budget never guarantees exploration of every possible proof.

With early stopping at the first verified proof, all completed failed simulations
have reward zero; only the final successful simulation has reward one. Thus prior
and exploration counts dominate selection before discovery. This is a sparse-reward
baseline, not a learned value network. The next block should collect richer search
experience and estimate success from partial states. No completeness guarantee.

Exit codes: 0 verified, 1 real countermodel, 3 unknown, 2 invalid input/error.
Stats files must not already exist. Certificate export occurs only after verification.

## Experiment

On the existing 119-problem held-out split, seed 42, 256 simulations and 10,000
work units per problem, all five modes verified 119/119 problems. Symbolic DFS
used 3,527 units; neural DFS 3,491; UCT and uniform PUCT each 5,776; neural PUCT
9,539. Neural PUCT is not an improvement on this dataset. An initial sharper
prior variant solved only 116/119 before we added the uniform mixture and forced
initial exploration. These design choices were influenced by this benchmark,
so it should now be treated as a development benchmark rather than a pristine
held-out estimate. Use a new untouched benchmark for final evaluation. Timings
are machine dependent and not evidence of an asymptotic speedup.
