"""Check arithmetic theory membership in addition to first-order derivability."""
from logos.arithmetic.theory import validate_formula, validate_premises
from logos.verification import fol_certificate


def save(path, root, premises, goal, *, theory='pa'):
    validate_formula(goal)
    validate_premises(premises, theory)
    fol_certificate.save(path, root, premises, goal)


def load(path, *, theory='pa', expected_goal=None):
    root, premises, goal, checked = fol_certificate.load(path, expected_goal=expected_goal)
    validate_formula(goal)
    validate_premises(premises, theory)
    return root, premises, goal, checked
