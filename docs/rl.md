# Reinforcement learning for proof search

Block 14 introduces a NumPy policy/value model trained from sampled proof attempts.
No teacher-rule labels are used in its updates. Training problems are selected only
from the audited training partition. Validation measures the initial and final
policies with a fixed independent random stream per problem; test is not used.

## Environment and action features

The environment reuses the symbolic prover's saturation, candidate generation,
cycle checks, depth and work limits, and plan materialization. At each branch a
single action is sampled; all required subgoals must succeed. This is an episodic
search process with recursive control state. The observed feature vector is a
lossy projection, not a complete Markov state. Failed or truncated attempts
receive zero reward, not a mathematical falsity label. A positive reward requires
an independently verified complete proof for the requested goal and premises.

The state vector has 305 dimensions (304 structural features plus remaining depth).
Each candidate has 630 dimensions (state, 304 augmented structural features,
17 rule flags and four action-specific scalars). Subgoals and hypotheses are
encoded as paired roles, and the source's position in the visible context is
included. Counts are log1p transformed; these features can still collide.

## Learning

A shared actor MLP assigns a scalar score to each available action; a softmax
across candidates defines the policy. A separate critic MLP predicts discounted
success. With hidden width 32, each MLP has two output logits. Collection uses
an epsilon-uniform mixture with linearly decaying epsilon. The REINFORCE update
uses discounted returns, an estimated value baseline, and the derivative of the
mixture log-probability (the policy-component posterior times the pure policy
log-probability derivative). Actor updates use only the current trajectory.
The critic is fitted by soft-target cross entropy on a bounded replay buffer;
older samples approximate the current policy's value, not an exact on-policy
estimate. Discounting favors earlier success. Unsupported encodings fall back
to uniform selection and are omitted from learning; discounting counts recorded
decisions. All differentiation is explicit NumPy, with Adam updates.

The actor is usable as the existing DFS or PUCT scorer. The critic is currently
used as a training baseline, not as an MCTS leaf evaluator. MCTS visit-target
training, learned tree value backup, optimizer-state resume and an exact Markov
state are not implemented. The saved checkpoint contains actor and critic weights
and schema information, not optimizer or replay state.

## Commands

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 logos rl-train datasets/generated/v1 --episodes 500 --output runs/rl-v1
logos rl-evaluate datasets/generated/v1 --model runs/rl-v1/model.npz --split validation --count 500
logos rl-prove 'P | !P' --model runs/rl-v1/model.npz --strategy dfs
logos rl-prove 'P | !P' --model runs/rl-v1/model.npz --strategy puct
logos rl-benchmark datasets/generated/v1 --model runs/rl-v1/model.npz --split validation --count 500
```

The existing benchmark's `neural-dfs` and `neural-puct` names refer to the RL
actor when called through `rl-benchmark`. Use `mcts-benchmark` with the older ANN
checkpoint to compare the supervised model under the same settings.

## Development experiment

On the original 1,000-problem dataset, 500 episodes with seed 42, width 32,
Adam learning rate .001, gamma .99, and initial epsilon .2 improved the
single-rollout validation result from 77/92 to 79/92 solved. Work decreased
from 3190 to 2228 units. The replay contained 852 decision states. All five
benchmark strategies solved 92/92 with a 10,000-work and 128-simulation budget.
Symbolic DFS used 4199 work units, learned DFS 4149, uniform PUCT 6881, and
learned PUCT 5959. Neural overhead still increased elapsed runtime. This is a
small development experiment, not evidence of broad generalization or a
statistically established speedup. Fresh out-of-distribution evaluation remains
necessary.
