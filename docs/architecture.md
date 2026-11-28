# Architecture

Source text -> tokenizer -> parser -> immutable syntax tree.

The syntax tree now feeds the classical semantics engine: a postfix compiler,
Boolean stack evaluator, streamed valuation generator, formula classifier and
entailment checker. This engine provides exhaustive bounded semantic decisions
and countermodels, not derivations in a formal proof calculus.

The normal-form engine transforms ASTs using classical equivalences. The semantics
engine independently checks equivalence and can return distinguishing valuations.
See [normal forms](normal-forms.md).

The deduction builder consumes ASTs and explicit inference actions, checks
rule applicability and scope visibility, and produces immutable proof records.
See [natural deduction](deduction.md).

The independent verification kernel checks the explicit proof records without calling
the deduction builder or semantics engine. It reconstructs scopes and dependencies,
checks all rule instances, and supports versioned JSON certificates. See
[verification](verification.md).

The symbolic search engine now constructs immutable proof plans using bounded
forward and backward chaining, iterative deepening, case splitting and reductio.
It replays plans into scoped proofs, then independently verifies them.
See [automated search](search.md).
A later neural model ranks candidate inference actions; it cannot certify proofs.
A future Lean adapter will offer external formal checking. No neural packages are
required for this block. See [semantics](semantics.md).

The dataset generator samples formula templates and random formulas, invokes the bounded
prover, and extracts teacher-forced local inference examples from checked certificates.
Problem-level structural groups keep atom-renamed copies in the same data partition.
JSONL splits and a manifest are audited before model training. See [datasets](datasets.md).

The dependency-free neural encoder consumes audited local deduction states. It emits
versioned prefix/postfix sequences, segment IDs and fixed-width structural features.
The target rule label is kept separate from all input features. Dynamic collation
provides padding and attention masks. See [encoding](encoding.md).

The optional NumPy MLP consumes the 304 structural features, standardized using
training statistics only. It predicts 17 local inference-rule classes with manually
implemented backpropagation. Validation loss selects a checkpoint; held-out test
metrics are computed separately. Neural outputs do not certify proofs or yet steer
the symbolic search. See [ANN training](ann.md).

The local rule predictor reuses saved MLP checkpoints and encoding statistics. An
independent immediate applicability filter ranks only directly available inferences
when requested. The report evaluates both the neural model and a fixed-order symbolic
baseline on audited proof states. This is not recursive search or proof verification.
See [rule prediction](prediction.md).

## Block 12: Guided proof search

The search engine enumerates structural candidate actions at a branching goal. A scorer
may prioritize these actions; the same search executes their subgoals and reconstructs
natural deduction plans. A separate kernel checks all accepted plans. The existing
local-rule ANN provides an experimental prior, without pruning or applicability masking.
Bounded diagnostic traces record the available choices, order and local outcomes.

## Monte Carlo proof search (Block 13)

The alternative `mcts-prove` backend replays partial decision histories through
existing natural deduction candidate generation and forward saturation. UCT or
PUCT selects a tree edge, then a stochastic rollout explores remaining obligations.
Only independently verified complete derivations receive reward one. Existing DFS
search is preserved as a baseline. See [MCTS](mcts.md) for details.

### Episodic reinforcement learning

The RL environment samples individual proof-search actions. The independent
kernel supplies terminal success, and discounted returns train an action-specific
actor with a replay-fitted value baseline. The actor can order DFS actions or
supply PUCT priors. The critic does not yet evaluate MCTS leaves. See [RL](rl.md).

## Block 15: First-order syntax and variable binding

The `logic.first_order` and `parser.first_order` modules define a separate syntax
layer for terms, predicates, equality and quantifiers. Free-variable analysis,
alpha equivalence and capture-avoiding substitution operate on immutable trees.
The `fol-*` CLI family uses this layer without changing the propositional proof
kernel or checkpoint formats. See [first-order syntax](first_order.md).

## Block 16: First-order proof search

A separate classical first-order proof-tree calculus uses lexical assumption
contexts and fresh constant eigenparameters. The checker does not call proof
search. Search combines forward saturation, goal-directed introductions,
case splits, reductio, a finite term pool and unification for direct atomic
instances. The first-order certificates have a distinct JSON schema and cannot
be mistaken for propositional certificates. See [quantified proofs](fol_proof.md).

## Block 17: Arithmetic theory layer

Arithmetic goals use the first-order AST. The arithmetic search engine constructs
proof trees using oriented equations and explicit induction instances. A theory
membership checker admits only the selected recursion/PA axioms and syntactically
valid induction instances, and the existing FOL kernel checks every proof node.
The existing propositional and neural paths are unchanged. See [arithmetic](arithmetic.md).

## Block 18: External Lean verification

Verified propositional line certificates and first-order proof trees can be translated
into explicit Lean 4 declarations. Arithmetic proofs additionally discharge theory
axioms and induction instances over `Nat`. The bridge checks the original certificate
before translation and can invoke a pinned Lean toolchain for an independent external
check. See [Lean bridge](lean.md) for the semantic boundary and commands.

## Mathlib library-assisted backend (Block 19)

A separate Lean-backed path indexes theorem names and types, ranks candidate
lemmas lexically or with a small relevance MLP, and checks restricted closed Nat
goals through `lake env lean`. Axiom auditing rejects unexpected dependencies.
This does not change the internal proof kernels, proof certificates or trained
propositional policies. See [Mathlib integration](mathlib.md).

## Block 20: Scientific benchmarking and optimization

The `benchmark` package generates semantically labelled compositional problems
without requiring a solver to succeed, rejects duplicate structural groups and
optionally excludes groups from an audited dataset. The runner compares fixed
policies under matched symbolic work budgets, checks returned proofs and
countermodels, rotates mode order, and records per-family and per-seed results.
The bounded exact-state LRU cache memoizes deterministic policy scores, never proof
validity. Cached and uncached runs must agree on proof fingerprints, outcome,
countermodel and work. See [benchmark methodology](benchmark.md).

## Block 21: Interactive theorem workspace

The terminal workspace retains a goal, ordered premises, search settings and an
optional in-memory deduction. Automated commands delegate to existing CLI backends;
manual proof steps use the existing builder and finish through the independent
kernel. Certificate checks bind to the current problem. The interface adds no
trusted inference rules. See [workspace guide](workspace.md).
