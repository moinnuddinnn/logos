# Security Policy

## Supported Versions

Security and mathematical soundness corrections are currently
maintained on the main development branch. Users should prefer
the newest available prerelease.

LOGOS remains experimental research software.

## Reporting a Vulnerability

Please report security vulnerabilities privately through GitHub's
private vulnerability reporting feature:

https://github.com/moinnuddinnn/logos/security/advisories/new

Do not disclose exploitable vulnerabilities in public issues
before maintainers have investigated them.

## Mathematical Soundness

LOGOS treats violations of mathematical soundness as serious defects.

Examples include:

- Acceptance of invalid mathematical derivations.
- Acceptance of forged proof certificates.
- Incorrect natural deduction inference rules.
- Invalid quantifier generalization.
- Violations of assumption scope.
- Unauthorized arithmetic axioms.
- Incorrect mathematical induction instances.
- Bypassing independent verification.
- Incorrectly reporting a rejected Lean proof as verified.

Failure to discover a valid proof is not necessarily a soundness
defect. LOGOS implements bounded and incomplete proof search.

## Application Security

Report vulnerabilities involving:

- Arbitrary command execution.
- Path traversal.
- Unauthorized filesystem access.
- API origin validation bypass.
- Unsafe model or certificate loading.
- Dependency vulnerabilities.
- Resource exhaustion.
- Unauthorized access to local mathematical data.

## Reporting Information

Where possible, include:

- LOGOS version and Git commit.
- Operating system and Python version.
- Affected mathematical backend.
- Minimal reproducible example.
- Mathematical expression and premises.
- Relevant proof certificate.
- Expected and actual behavior.
- Error logs and potential impact.

Remove credentials and sensitive personal information before
submitting reports.

## Deployment Limitations

LOGOS Studio is a local-first research application.

The backend and frontend should remain bound to loopback addresses.
Authentication and multi-user isolation are not currently provided.

Do not expose the application directly to the public internet.

## Responsible Disclosure

We encourage coordinated disclosure and constructive collaboration
when investigating and correcting security vulnerabilities.

Security fixes must preserve independent mathematical verification
and should include appropriate regression tests.
