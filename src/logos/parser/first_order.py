"""Bounded recursive descent parser for first-order formulas and terms."""

import re
from dataclasses import dataclass

from logos.logic.ast import BinaryOp
from logos.logic.first_order import (
    Conn,
    Eq,
    FOLError,
    Formula,
    Fun,
    Neg,
    Pred,
    Quant,
    Quantifier,
    Term,
    Truth,
    Var,
    children,
    signature,
)

_TOKEN = re.compile(
    r"\s+|<->|<=>|->|=>|&&|\|\||[A-Za-z_][A-Za-z_0-9]*|"
    r"[0-9]+|[?(),.!~&|=+*×¬∧∨→↔∀∃⊤⊥]"
)
MAX_TOKENS = 1024
MAX_DEPTH = 64
MAX_NUMERAL = 60
MAX_AST_NODES = 4096


@dataclass(frozen=True)
class Token:
    text: str
    offset: int


def tokenize(source: str) -> tuple[Token, ...]:
    tokens = []
    pos = 0
    while pos < len(source):
        match = _TOKEN.match(source, pos)
        if match is None:
            raise FOLError(f"Unexpected character {source[pos]!r} at offset {pos}")
        word = match.group()
        if not word.isspace():
            tokens.append(Token(word, pos))
            if len(tokens) > MAX_TOKENS:
                raise FOLError("First-order token limit exceeded")
        pos = match.end()
    return (*tokens, Token("", len(source)))


class Parser:
    def __init__(self, source: str):
        self.tokens = tokenize(source)
        self.index = 0
        self.binders: list[str] = []
        self.depth = 0
        self.paren_end: dict[int, int] = {}
        opens: list[int] = []
        for i, token in enumerate(self.tokens):
            if token.text == "(":
                opens.append(i)
            elif token.text == ")" and opens:
                self.paren_end[opens.pop()] = i

    @property
    def current(self):
        return self.tokens[self.index]

    def take(self, *options):
        if self.current.text in options:
            word = self.current.text
            self.index += 1
            return word
        return None

    def expect(self, word):
        if self.take(word) is None:
            self.error(f"Expected {word!r}")

    def error(self, message):
        raise FOLError(f"{message} at offset {self.current.offset}")

    def name(self):
        word = self.current.text
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", word):
            self.error("Expected identifier")
        if word in {"forall", "exists", "true", "false"}:
            self.error("Expected non-reserved identifier")
        self.index += 1
        return word

    def enter(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            self.error("First-order nesting limit exceeded")

    def term(self):
        return self.sum_tail(self.product_tail(self.term_atom()))

    def sum_tail(self, left):
        while self.take("+"):
            right = self.product_tail(self.term_atom())
            left = Fun("add", (left, right))
        return left

    def product_tail(self, left):
        while self.take("*", "×"):
            left = Fun("mul", (left, self.term_atom()))
        return left

    def term_atom(self):
        self.enter()
        try:
            if self.take("?"):
                return Var(self.name())
            word = self.current.text
            if word.isascii() and word.isdecimal():
                if len(word) > 1 and word.startswith("0"):
                    self.error("Numeral must not have leading zeros")
                if len(word) > len(str(MAX_NUMERAL)) or int(word) > MAX_NUMERAL:
                    self.error(f"Numeral limit exceeded (maximum {MAX_NUMERAL})")
                self.index += 1
                result: Term = Fun("zero")
                for _ in range(int(word)):
                    result = Fun("succ", (result,))
                return result
            if self.take("("):
                result = self.term()
                self.expect(")")
                return result
            name = self.name()
            if self.take("("):
                return Fun(name, self.arguments())
            return Var(name) if name in self.binders else Fun(name)
        finally:
            self.depth -= 1

    def arguments(self):
        if self.take(")"):
            return ()
        terms = [self.term()]
        while self.take(","):
            terms.append(self.term())
        self.expect(")")
        return tuple(terms)

    def formula(self):
        left = self.implication()
        while self.take("<->", "<=>", "↔"):
            left = Conn(BinaryOp.IFF, left, self.implication())
        return left

    def implication(self):
        parts = [self.disjunction()]
        while self.take("->", "=>", "→"):
            parts.append(self.disjunction())
        result = parts.pop()
        for part in reversed(parts):
            result = Conn(BinaryOp.IMPLIES, part, result)
        return result

    def disjunction(self):
        left = self.conjunction()
        while self.take("|", "||", "∨"):
            left = Conn(BinaryOp.OR, left, self.conjunction())
        return left

    def conjunction(self):
        left = self.unary()
        while self.take("&", "&&", "∧"):
            left = Conn(BinaryOp.AND, left, self.unary())
        return left

    def unary(self):
        self.enter()
        try:
            if self.take("!", "~", "¬"):
                return Neg(self.unary())
            quant = self.take("forall", "exists", "∀", "∃")
            if quant:
                names = [self.name()]
                while re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", self.current.text):
                    name = self.name()
                    if name in names:
                        self.error("Duplicate binder in quantifier group")
                    names.append(name)
                    if self.depth + len(names) - 1 > MAX_DEPTH:
                        self.error("First-order nesting limit exceeded")
                if not self.take(","):
                    self.expect(".")
                extra_depth = len(names) - 1
                self.depth += extra_depth
                self.binders.extend(names)
                try:
                    body = self.formula()
                finally:
                    del self.binders[-len(names):]
                    self.depth -= extra_depth
                kind = Quantifier.FORALL if quant in {"forall", "∀"} else Quantifier.EXISTS
                for name in reversed(names):
                    body = Quant(kind, Var(name), body)
                return body
            # A parenthesized expression is a term on the left of an
            # equality or arithmetic operator; otherwise it is a formula.
            closing = self.paren_end.get(self.index)
            term_group = closing is not None and self.tokens[closing + 1].text in {
                "=", "+", "*", "×",
            }
            if not term_group and self.take("("):
                node = self.formula()
                self.expect(")")
                return node
            if self.take("true", "⊤"):
                return Truth(True)
            if self.take("false", "⊥"):
                return Truth(False)
            # A name with arguments is a predicate unless followed by equality.
            start = self.index
            atom = self.term_atom()
            atom_end = self.index
            term = self.sum_tail(self.product_tail(atom))
            if self.take("="):
                return Eq(term, self.term())
            first = self.tokens[start].text
            if self.index != atom_end or first == "(" or first.isdecimal():
                self.error("Arithmetic term requires an equality")
            if isinstance(term, Var):
                # A bound name can still be a zero-arity predicate (separate namespace).
                if self.tokens[start].text == "?":
                    self.error("Variable is not a formula")
                return Pred(term.name)
            return Pred(term.name, term.args)
        finally:
            self.depth -= 1

    def finish(self):
        if self.current.text:
            self.error("Unexpected token " + repr(self.current.text))


def parse_formula(source: str) -> Formula:
    parser = Parser(source)
    try:
        formula = parser.formula()
        parser.finish()
        _check_depth(formula)
        signature(formula)
        return formula
    except RecursionError as exc:
        raise FOLError("First-order nesting limit exceeded") from exc


def parse_term(source: str) -> Term:
    parser = Parser(source)
    try:
        result = parser.term()
        parser.finish()
        _check_depth(result)
        return result
    except RecursionError as exc:
        raise FOLError("First-order nesting limit exceeded") from exc


def _check_depth(node):
    stack = [(node, 1)]
    count = 0
    while stack:
        current, depth = stack.pop()
        count += 1
        if count > MAX_AST_NODES:
            raise FOLError("First-order AST size limit exceeded")
        if depth > MAX_DEPTH:
            raise FOLError("First-order AST depth limit exceeded")
        stack.extend((child, depth + 1) for child in children(current))
