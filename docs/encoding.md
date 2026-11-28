# Block 9: Mathematical expression encoding

The encoder maps a local deduction state (goal, visible prior formulas, already
closed child subproofs, assumption depth) to two complementary representations.
It has no dependency on NumPy or PyTorch. It does not predict rules yet.

## Versioned vocabulary

`logos-encoding-v1` defines 79 tokens: padding (ID 0), sequence boundaries,
role markers, formula terminator, seven logical node symbols and 64 atom slots.
IDs are positions in `TOKENS`. Atom slots are allocated in first-occurrence
preorder across the goal, then the context, then each closed block's hypothesis
and result. The same atom always has the same slot in a state; bijective renaming
of atom names leaves the representation unchanged. Prefix and postfix traversal
use the same atom allocation. At most 64 distinct atoms are allowed per state.

Example: `logos encode 'Q' --premise 'P -> Q' --premise P` produces:

```
BOS GOAL ATOM_0 END CONTEXT IMPLIES ATOM_1 ATOM_0 END CONTEXT ATOM_1 END EOS
```

The segment IDs are 0 for boundaries/padding, 1 for goal, 2 for visible context,
3 for closed-block hypothesis and 4 for closed-block result. `END` separates
formulas; consecutive hypothesis/result pairs preserve block pairing in sequences.
The token budget defaults to 2048 (maximum 65536); overflow fails explicitly.

## Dense MLP features

For each of four roles (goal, context, block hypothesis, block result), count
formulas, total AST nodes, maximum tree depth, distinct atoms, and occurrences
of each of the 71 logical-node/atom tokens. Append four scalars: scope depth,
closed-block count, count of context formulas identical to the goal, and count of
closed-block results identical to the goal. This produces 4 * (4 + 71) + 4 = 304
integer features in a fixed order. The manifest records each feature name.
The dense representation is intentionally lossy (e.g. order can disappear);
sequence inputs preserve the encoded formula order. Normalize/standardize features
using training-only statistics when implementing the MLP in Block 10.

## Labels and leakage

The 17 rule IDs are positions in `LABELS` (the existing Rule enum order).
The target label, proof line IDs, selected reference IDs, selected block IDs,
problem family and eventual theorem certificate are excluded from inputs. The
label is stored separately. The local goal is the teacher-forced deduction line
conclusion, not the global search goal. Thus a classifier trained on this data
is not yet a proof-search policy. Multiple sound rules may establish a conclusion;
classification against one recorded label is not a logical correctness guarantee.

## Export and batching

```
logos dataset-encode datasets/generated/v1 --output datasets/generated/v1-encoded
```

The export first loads and independently audits all source records; no source
record is reread afterward. It preserves all source problem splits and all local
examples. If any row cannot be encoded, the output directory is not published.
The destination must not exist. Rows are unpadded JSONL with input_ids,
segment_ids, features, label, problem_id, group and line. The last three are
metadata, not model inputs. A manifest stores vocabulary, feature names, label
ordering, source digest, per-split row counts, class counts, maximum sequence
length and SHA-256 hashes of exact JSONL bytes. These hashes are not signatures.

`collate` dynamically pads a batch to its longest sequence (or a requested
larger width), produces 1/0 attention masks, and retains fixed-width features
and labels. `batches` groups an iterable without dropping the remainder. No
truncation or silent example dropping is permitted. The batch uses tuples of
integers, ready for a later tensor conversion.

```
from logos.neural import State, encode, collate
from logos.parser.parser import parse

row = encode(State(parse('Q'), (parse('P -> Q'), parse('P'))))
batch = collate([row], pad_to=16)
```

This is the encoding layer, not a training framework or a trained network.
