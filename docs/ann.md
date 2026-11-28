# Block 10: NumPy rule classifier

The default dense model has widths 304, 256, 128, 64, 17 and 120,337
trainable parameters. Hidden layers use ReLU and He initialization, output logits
use a stable softmax and cross-entropy. Gradients are derived explicitly with
matrix multiplication and the chain rule. No PyTorch or automatic differentiation
is used. SGD and bias-corrected Adam are supported.

## Run

```bash
python -m pip install -e '.[dev,ann]'
logos ann-check
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 logos ann-train datasets/generated/v1-encoded \
  --epochs 30 --batch-size 32 --output runs/ann-v1
logos ann-evaluate datasets/generated/v1-encoded --model runs/ann-v1/model.npz
```

Use a new output directory for every run. The checkpoint is an NPZ file containing
weights, normalization statistics and versioned label/feature metadata. Loading
uses `allow_pickle=False`. It is an inference checkpoint, not a resumable
optimizer snapshot. The JSON history includes the training configuration,
per-epoch train loss, validation loss/accuracy, and metrics for the selected epoch.

Training statistics are fit only on the training split. Mini-batches are shuffled
with a seeded random generator. Model selection minimizes validation cross-entropy.
The test split is not used by fit; evaluate only after fixing training choices.
Accuracy, top-3 accuracy, macro-F1 over all 17 labels (absent classes contribute
zero), confusion matrix and training-majority baseline are reported. Exact
numerical reproducibility across platforms and BLAS implementations is not guaranteed.

The encoded dataset loader validates feature/label schema, checksums, counts and
cross-split problem/group IDs. These checks detect accidental corruption but do not
authenticate data against a maliciously rewritten manifest. Encode from audited
source certificates for provenance. Checkpoints should be treated as trusted local
artifacts, not arbitrary hostile archives.

The task is teacher-forced local deduction rule classification. The encoder has
access to the desired local conclusion, which is not necessarily known during
proof search. High accuracy is not theorem-proving success and does not establish
mathematical generalization to unseen families. Neural search guidance is a future
milestone; only the independent proof kernel certifies mathematical proofs.
