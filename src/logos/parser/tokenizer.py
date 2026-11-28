"""Tokenize propositional logic using longest-match operators."""

from dataclasses import dataclass
from enum import Enum


class Kind(str, Enum):
    IDENT = "IDENT"
    NOT = "NOT"
    AND = "AND"
    OR = "OR"
    IMPLIES = "IMPLIES"
    IFF = "IFF"
    TRUE = "TRUE"
    FALSE = "FALSE"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    EOF = "EOF"


@dataclass(frozen=True)
class Token:
    kind: Kind
    text: str
    position: int


class TokenizeError(ValueError):
    def __init__(self, source: str, position: int):
        self.position = position
        super().__init__(f"Unexpected character {source[position]!r} at offset {position}")


OPERATORS = {
    "<->": Kind.IFF, "<=>": Kind.IFF, "->": Kind.IMPLIES, "=>": Kind.IMPLIES,
    "&&": Kind.AND, "||": Kind.OR, "!": Kind.NOT, "~": Kind.NOT,
    "&": Kind.AND, "|": Kind.OR, "¬": Kind.NOT, "∧": Kind.AND,
    "∨": Kind.OR, "→": Kind.IMPLIES, "↔": Kind.IFF,
    "⊤": Kind.TRUE, "⊥": Kind.FALSE, "(": Kind.LPAREN, ")": Kind.RPAREN,
}
SORTED_OPERATORS = sorted(OPERATORS, key=len, reverse=True)
KEYWORDS = {"true": Kind.TRUE, "false": Kind.FALSE}


def tokenize(source: str) -> list[Token]:
    tokens = []
    i = 0
    while i < len(source):
        c = source[i]
        if c.isspace():
            i += 1
            continue
        if c.isalpha() or c == "_":
            start = i
            i += 1
            while i < len(source) and (source[i].isalnum() or source[i] == "_"):
                i += 1
            word = source[start:i]
            tokens.append(Token(KEYWORDS.get(word, Kind.IDENT), word, start))
            continue
        for op in SORTED_OPERATORS:
            if source.startswith(op, i):
                tokens.append(Token(OPERATORS[op], op, i))
                i += len(op)
                break
        else:
            raise TokenizeError(source, i)
    tokens.append(Token(Kind.EOF, "", len(source)))
    return tokens
