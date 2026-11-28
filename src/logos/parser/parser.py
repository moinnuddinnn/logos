"""Recursive descent parser for propositional logic."""

from logos.logic.ast import Atom, Binary, BinaryOp, Constant, Formula, Not
from logos.parser.tokenizer import Kind, Token, tokenize


class ParseError(ValueError):
    def __init__(self, token: Token, message: str):
        self.position = token.position
        self.token = token
        super().__init__(f"{message} at offset {token.position}")


class _Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.index = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.index]

    def accept(self, kind: Kind) -> bool:
        if self.current.kind == kind:
            self.index += 1
            return True
        return False

    def iff(self) -> Formula:
        node = self.implies()
        while self.accept(Kind.IFF):
            node = Binary(BinaryOp.IFF, node, self.implies())
        return node

    def implies(self) -> Formula:
        node = self.disjunction()
        if self.accept(Kind.IMPLIES):
            return Binary(BinaryOp.IMPLIES, node, self.implies())
        return node

    def disjunction(self) -> Formula:
        node = self.conjunction()
        while self.accept(Kind.OR):
            node = Binary(BinaryOp.OR, node, self.conjunction())
        return node

    def conjunction(self) -> Formula:
        node = self.unary()
        while self.accept(Kind.AND):
            node = Binary(BinaryOp.AND, node, self.unary())
        return node

    def unary(self) -> Formula:
        if self.accept(Kind.NOT):
            return Not(self.unary())
        if self.accept(Kind.LPAREN):
            node = self.iff()
            if not self.accept(Kind.RPAREN):
                raise ParseError(self.current, "Expected ')'")
            return node
        token = self.current
        if self.accept(Kind.IDENT):
            return Atom(token.text)
        if self.accept(Kind.TRUE):
            return Constant(True)
        if self.accept(Kind.FALSE):
            return Constant(False)
        raise ParseError(token, "Expected an atom, constant, negation or '('")


def parse(source: str) -> Formula:
    """Parse exactly one formula; reject missing operands and trailing tokens."""
    parser = _Parser(tokenize(source))
    try:
        node = parser.iff()
    except RecursionError as exc:
        raise ParseError(parser.current, "Formula nesting exceeds parser capacity") from exc
    if parser.current.kind != Kind.EOF:
        raise ParseError(parser.current, "Unexpected trailing token")
    return node
