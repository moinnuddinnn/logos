import pytest

from logos.parser.tokenizer import Kind, Token, TokenizeError, tokenize


@pytest.mark.parametrize("source,kind", [
    ("!", Kind.NOT), ("~", Kind.NOT), ("¬", Kind.NOT),
    ("&", Kind.AND), ("&&", Kind.AND), ("∧", Kind.AND),
    ("|", Kind.OR), ("||", Kind.OR), ("∨", Kind.OR),
    ("->", Kind.IMPLIES), ("=>", Kind.IMPLIES), ("→", Kind.IMPLIES),
    ("<->", Kind.IFF), ("<=>", Kind.IFF), ("↔", Kind.IFF),
    ("⊤", Kind.TRUE), ("⊥", Kind.FALSE), ("true", Kind.TRUE),
    ("false", Kind.FALSE), ("(", Kind.LPAREN), (")", Kind.RPAREN),
])
def test_operators(source, kind):
    assert tokenize(source) == [Token(kind, source, 0), Token(Kind.EOF, "", len(source))]


def test_formula():
    assert [t.kind for t in tokenize("(P -> Q) & ¬R")] == [
        Kind.LPAREN, Kind.IDENT, Kind.IMPLIES, Kind.IDENT, Kind.RPAREN,
        Kind.AND, Kind.NOT, Kind.IDENT, Kind.EOF,
    ]


def test_positions():
    assert tokenize(" P\n→ Q_2") == [
        Token(Kind.IDENT, "P", 1), Token(Kind.IMPLIES, "→", 3),
        Token(Kind.IDENT, "Q_2", 5), Token(Kind.EOF, "", 8),
    ]


def test_keywords_are_whole_words():
    assert tokenize("trueish")[0].kind == Kind.IDENT


def test_empty():
    assert tokenize("  ") == [Token(Kind.EOF, "", 2)]


def test_bad_character():
    with pytest.raises(TokenizeError) as err:
        tokenize("P @ Q")
    assert err.value.position == 2
