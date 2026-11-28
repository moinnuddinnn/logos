"""Versioned, dependency-free encodings of local deduction states."""

from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from logos.logic.ast import Atom, Binary, BinaryOp, Constant, Formula, Not, children
from logos.parser.parser import parse
from logos.proof.deduction import Rule

SCHEMA = "logos-encoding-v1"
TOKENS = (
    "PAD", "BOS", "EOS", "GOAL", "CONTEXT", "BLOCK_HYP", "BLOCK_RESULT", "END",
    "TRUE", "FALSE", "NOT", "AND", "OR", "IMPLIES", "IFF",
    *(f"ATOM_{i}" for i in range(64)),
)
TOKEN_IDS = {token: i for i, token in enumerate(TOKENS)}
LABELS = tuple(rule.value for rule in Rule)
LABEL_IDS = {label: i for i, label in enumerate(LABELS)}
ROLES = ("goal", "context", "block_hyp", "block_result")
NODE_TOKENS = TOKENS[8:]
FEATURE_NAMES = tuple(
    f"{role}.{name}" for role in ROLES
    for name in ("formulas", "nodes", "max_depth", "distinct_atoms", *NODE_TOKENS)
) + ("scope_depth", "closed_blocks", "context_goal_matches", "block_result_goal_matches")
DEFAULT_MAX_TOKENS = 2048


class EncodingError(ValueError):
    """Unsupported or malformed encoding input."""


@dataclass(frozen=True)
class State:
    goal: Formula
    context: tuple[Formula, ...] = ()
    closed_blocks: tuple[tuple[Formula, Formula], ...] = ()
    scope_depth: int = 0


@dataclass(frozen=True)
class Encoded:
    input_ids: tuple[int, ...]
    segment_ids: tuple[int, ...]
    features: tuple[int, ...]
    label: int | None = None


@dataclass(frozen=True)
class Batch:
    input_ids: tuple[tuple[int, ...], ...]
    segment_ids: tuple[tuple[int, ...], ...]
    attention_mask: tuple[tuple[int, ...], ...]
    features: tuple[tuple[int, ...], ...]
    labels: tuple[int | None, ...]


def state_from_example(example: dict) -> State:
    """Consume inputs only: never read labels, refs, line IDs, or future proof lines."""
    try:
        return State(parse(example["goal"]),
                     tuple(parse(p["formula"]) for p in example["context"]),
                     tuple((parse(b["hypothesis"]), parse(b["result"]))
                           for b in example["closed_blocks"]), len(example["scope"]))
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise EncodingError(f"Invalid deduction example: {exc}") from exc


def _node_token(node: Formula, names: dict[str, int]) -> str:
    if isinstance(node, Atom):
        if node.name not in names:
            if len(names) >= 64:
                raise EncodingError("State exceeds 64 distinct atoms")
            names[node.name] = len(names)
        return f"ATOM_{names[node.name]}"
    if isinstance(node, Constant):
        return "TRUE" if node.value else "FALSE"
    if isinstance(node, Not):
        return "NOT"
    if isinstance(node, Binary) and isinstance(node.op, BinaryOp):
        return node.op.name
    raise EncodingError("Invalid formula node")


def _formula_tokens(formula: Formula, names: dict[str, int], order: str, budget: int):
    """Iterative traversal; atom slots always assigned in preorder."""
    prefix, postfix, depth = [], [], 0
    stack = [(formula, 1, None)]
    while stack:
        node, level, token = stack.pop()
        if token is not None:
            postfix.append(token)
            continue
        if len(prefix) >= budget:
            raise EncodingError("State exceeds token budget")
        token = _node_token(node, names)
        prefix.append(token)
        depth = max(depth, level)
        stack.append((node, level, token))
        stack.extend((child, level + 1, None) for child in reversed(children(node)))
    return (prefix if order == "prefix" else postfix), depth


def encode(state: State, *, order: str = "prefix", max_tokens: int = DEFAULT_MAX_TOKENS,
           label: str | None = None) -> Encoded:
    if order not in ("prefix", "postfix"):
        raise EncodingError("Order must be prefix or postfix")
    if type(max_tokens) is not int or not 5 <= max_tokens <= 65536:
        raise EncodingError("max_tokens must be between 5 and 65536")
    if type(state.scope_depth) is not int or state.scope_depth < 0:
        raise EncodingError("Invalid scope depth")
    if label is not None and label not in LABEL_IDS:
        raise EncodingError(f"Unknown rule label: {label}")
    names: dict[str, int] = {}
    ids = [TOKEN_IDS["BOS"]]
    segments = [0]
    counters = [Counter() for _ in ROLES]
    depths = [0] * len(ROLES)
    sizes = [0] * len(ROLES)

    def append_formula(formula, role, marker):
        tokens, depth = _formula_tokens(formula, names, order, max_tokens - len(ids) - 3)
        payload = [marker, *tokens, "END"]
        ids.extend(TOKEN_IDS[t] for t in payload)
        segments.extend([role + 1] * len(payload))
        counters[role].update(tokens)
        depths[role] = max(depths[role], depth)
        sizes[role] += 1

    append_formula(state.goal, 0, "GOAL")
    for formula in state.context:
        append_formula(formula, 1, "CONTEXT")
    for hypothesis, result in state.closed_blocks:
        append_formula(hypothesis, 2, "BLOCK_HYP")
        append_formula(result, 3, "BLOCK_RESULT")
    ids.append(TOKEN_IDS["EOS"])
    segments.append(0)
    features = []
    for i, counts in enumerate(counters):
        features.extend((sizes[i], sum(counts.values()), depths[i],
                         sum(t.startswith("ATOM_") for t in counts)))
        features.extend(counts[t] for t in NODE_TOKENS)
    features.extend((state.scope_depth, len(state.closed_blocks),
                     sum(f == state.goal for f in state.context),
                     sum(r == state.goal for _, r in state.closed_blocks)))
    return Encoded(tuple(ids), tuple(segments), tuple(features),
                   LABEL_IDS[label] if label is not None else None)


def encode_example(example: dict, **kwargs) -> Encoded:
    try:
        label = example["label"]
        if not isinstance(label, str):
            raise EncodingError("Expected a rule label string")
        return encode(state_from_example(example), label=label, **kwargs)
    except KeyError as exc:
        raise EncodingError("Missing rule label") from exc


def collate(rows: Iterable[Encoded], *, pad_to: int | None = None) -> Batch:
    items = tuple(rows)
    if not items:
        raise EncodingError("Cannot batch zero examples")
    longest = max(len(row.input_ids) for row in items)
    width = longest if pad_to is None else pad_to
    if type(width) is not int or not longest <= width <= 65536:
        raise EncodingError("Invalid padding width; truncation is not permitted")
    if any(len(r.input_ids) != len(r.segment_ids) or len(r.features) != len(FEATURE_NAMES)
           for r in items):
        raise EncodingError("Malformed encoded row")
    return Batch(
        tuple(r.input_ids + (0,) * (width - len(r.input_ids)) for r in items),
        tuple(r.segment_ids + (0,) * (width - len(r.input_ids)) for r in items),
        tuple((1,) * len(r.input_ids) + (0,) * (width - len(r.input_ids)) for r in items),
        tuple(r.features for r in items), tuple(r.label for r in items),
    )


def batches(rows: Iterable[Encoded], batch_size: int = 32) -> Iterator[Batch]:
    if type(batch_size) is not int or not 1 <= batch_size <= 1024:
        raise EncodingError("batch_size must be between 1 and 1024")
    pending = []
    for row in rows:
        pending.append(row)
        if len(pending) == batch_size:
            yield collate(pending)
            pending = []
    if pending:
        yield collate(pending)
