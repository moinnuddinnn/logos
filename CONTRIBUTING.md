# Contributing to LOGOS

Thank you for your interest in contributing to LOGOS, an open-source
neuro-symbolic theorem prover and mathematical research environment.

We welcome contributions from mathematicians, computer scientists,
AI researchers, software engineers and students.

## Areas of Contribution

- Mathematical logic and automated theorem proving
- Natural deduction and proof verification
- Neural networks and reinforcement learning
- Monte Carlo tree search
- First-order logic and mathematical induction
- Lean 4 and Mathlib integration
- Mathematical parsing and representation
- React and TypeScript frontend development
- Scientific benchmarking and reproducibility
- Documentation and testing

## Development Environment

Clone the repository:

    git clone https://github.com/moinnuddinnn/logos.git
    cd logos

Create a Python environment:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -e ".[dev,ann,studio]"

Install frontend dependencies:

    cd studio
    npm ci
    npm run build
    cd ..

Launch LOGOS Studio:

    bash scripts/studio.sh

See docs/lean.md and docs/mathlib.md for external mathematical
verification dependencies.

## Contribution Workflow

1. Fork the repository.
2. Create a descriptive feature branch.
3. Implement your changes.
4. Add appropriate regression tests.
5. Run linting and tests.
6. Commit changes with descriptive messages.
7. Submit a pull request explaining the contribution.

## Testing

Run Python linting and regression tests:

    ruff check .
    python -m pytest --cov=logos --cov-report=term-missing

Run frontend verification:

    cd studio
    npm run build
    npm run test:e2e

Lean and Mathlib integration changes require external verification
using the project's pinned toolchain.

## Mathematical Soundness

Mathematical correctness is a fundamental requirement of LOGOS.

Contributions must preserve:

- Independent proof verification.
- Correct inference-rule application.
- Assumption scope restrictions.
- Capture-avoiding substitution.
- Quantifier and eigenvariable conditions.
- Arithmetic theory membership.
- Mathematical induction requirements.
- Lean and Mathlib verification boundaries.

Neural models may guide mathematical proof search but must never
replace or bypass independent proof verification.

An unsuccessful proof search must not be represented as a disproof.

## Research Contributions

Experimental contributions should document:

- Mathematical datasets and generation methods.
- Training configurations and hyperparameters.
- Random seeds.
- Model architectures.
- Computational budgets.
- Evaluation metrics.
- Hardware and software environments.
- Known limitations and unsuccessful experiments.

Claims about neural reasoning performance must be supported by
reproducible experimental evidence.

## Commit Conventions

Use descriptive commit prefixes:

- feat: New functionality
- fix: Bug correction
- perf: Performance improvement
- test: Testing improvements
- docs: Documentation changes
- refactor: Internal restructuring
- ci: Continuous integration
- build: Build and dependency management

## Code of Conduct

All contributors must follow CODE_OF_CONDUCT.md.

## License

Contributions are governed by the project's Apache License 2.0.
Contributors must have the necessary rights to submit their work.
