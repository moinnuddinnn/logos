import pytest

from logos.logic import Atom, Binary, BinaryOp, Constant, Not, format_formula
from logos.parser import ParseError, TokenizeError, parse

P, Q, R = (Atom(name) for name in "PQR")


@pytest.mark.parametrize("source,expected", [
    ("P", P), ("true", Constant(True)), ("⊥", Constant(False)),
    ("!!P", Not(Not(P))), ("(P)", P),
    ("P -> Q -> R", Binary(BinaryOp.IMPLIES, P, Binary(BinaryOp.IMPLIES, Q, R))),
    ("P & Q & R", Binary(BinaryOp.AND, Binary(BinaryOp.AND, P, Q), R)),
    ("P | Q | R", Binary(BinaryOp.OR, Binary(BinaryOp.OR, P, Q), R)),
    ("P <-> Q <-> R", Binary(BinaryOp.IFF, Binary(BinaryOp.IFF, P, Q), R)),
    ("P | Q & R", Binary(BinaryOp.OR, P, Binary(BinaryOp.AND, Q, R))),
    ("!P & Q", Binary(BinaryOp.AND, Not(P), Q)),
    ("P & Q -> R", Binary(BinaryOp.IMPLIES, Binary(BinaryOp.AND, P, Q), R)),
    ("P -> Q <-> R", Binary(BinaryOp.IFF, Binary(BinaryOp.IMPLIES, P, Q), R)),
    ("(P | Q) & R", Binary(BinaryOp.AND, Binary(BinaryOp.OR, P, Q), R)),
    ("¬P ∨ Q", Binary(BinaryOp.OR, Not(P), Q)),
    ("P || Q", Binary(BinaryOp.OR, P, Q)),
    ("P => Q", Binary(BinaryOp.IMPLIES, P, Q)),
])
def test_parse(source, expected):
    assert parse(source) == expected
    assert parse(format_formula(expected)) == expected
    assert parse(format_formula(expected, ascii=True)) == expected


@pytest.mark.parametrize("source,offset", [
    ("", 0), (" ", 1), ("P Q", 2), ("P ->", 4), ("(P", 2),
    ("P)", 1), ("()", 1), ("P & | Q", 4), ("!", 1), ("(P) Q", 4),
])
def test_invalid(source, offset):
    with pytest.raises(ParseError) as exc:
        parse(source)
    assert exc.value.position == offset
    assert f"offset {offset}" in str(exc.value)


def test_lexer_error_propagates():
    with pytest.raises(TokenizeError):
        parse("P @ Q")


def test_excessive_nesting():
    with pytest.raises(ParseError, match="nesting"):
        parse("!" * 10000 + "P")
