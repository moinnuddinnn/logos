# LOGOS Gentzen-Style Proof Trees

## Overview

LOGOS Studio supports graphical natural deduction inference
trees for verified first-order and arithmetic certificates.

This is a presentation layer, not a new sequent calculus
or a replacement verification kernel.

## Architecture

```text
Verified proof certificate
            |
      Proof-tree index
            |
     Gentzen renderer
      /          \
Interactive UI   Text export
```

## Mathematical Inference Rules

| Certificate rule | Mathematical notation |
|---|---|
| forall_intro | ∀I |
| forall_elim | ∀E |
| exists_intro | ∃I |
| exists_elim | ∃E |
| eq_refl | =R |
| eq_sym | =Sym |
| eq_trans | =Trans |
| eq_subst | =Subst |
| imp_intro | →I |
| imp_elim | →E |
| and_intro | ∧I |
| or_elim | ∨E |

## Proof Occurrences

Each proof node receives a deterministic occurrence identifier
derived from its position in the certificate.

Repeated formulas remain separate proof occurrences.

Child order is preserved exactly.

## Mathematical Metadata

Quantifier rules retain their instantiation terms.

Equality substitution retains its formula template and variable.

Branches under temporary assumptions are annotated according
to the kernel rule. These annotations are not complete
reconstructions of the assumption context.

Hypothesis nodes do not uniquely identify which premise or
temporary assumption supplied the formula.

## Arithmetic

Arithmetic certificates use the first-order proof-tree schema.

Arithmetic axioms, including admitted induction instances,
remain premises of the verified derivation.

The renderer does not invent a separate induction inference
rule that is absent from the certificate.

## Navigation

Select an inference node to inspect its formula and metadata.

Focus on a selected subtree to explore its premises.

Use Parent or Root to navigate through the derivation.

Display depth is limited to five levels at a time to prevent
large mathematical proofs from overwhelming the browser.

The underlying certificate is never truncated or modified.

## Resource Limits

The proof-tree index supports up to 10,000 nodes,
a maximum tree depth of 128 and at most three children per node,
matching the existing first-order certificate limits.

## Export

The textual tree export contains node identifiers, formulas,
internal rule names and available metadata.

It is a human-readable presentation artifact, not an
independently verifiable mathematical certificate.

Use Export certificate to retain the original JSON artifact.

## Testing

```sh
cd studio
npm run test:gentzen
npm run build
npm run test:e2e
```
