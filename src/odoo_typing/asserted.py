"""The field reads that a ``unittest`` assertion uses where an empty field fails the test.

A test reads a field Odoo does not require as if it were set::

    self.assertIn("<div>", view.arch)
    self.assertEqual(picking.name.replace("/", ""), "WHIN00001")
    self.assertTrue("extension" in view.key)

``arch``, ``name`` and ``key`` read ``False`` when empty, and then the argument raises
(``False.replace``, ``"extension" in False``), or the assertion does (``"<div>" in
False``, in ``assertIn``). An exception in a test fails it, as the assertion would: an
empty field there is what the test is run to find, so the read is typed as set
(:meth:`FieldValueHooks._required_value`).

:func:`assertion_reads` gives the member expressions in the arguments of the calls
``x.assert...(...)`` of a function that are used so, each with its call (the caller
checks that ``x`` is a ``unittest.TestCase``) and how it is used:

* ``False`` in its place raises (:data:`RAISES`): its attribute is read
  (``x.name.replace``), it is indexed or sliced (``x.name[0]``), iterated (``*x.name``,
  the ``for`` of a list, set or dict comprehension), or it is an operand of an arithmetic
  or ordering operator, or the right one of ``in`` / ``not in``. mypy reports each where
  ``bool`` has no such attribute or operation, which is where Python raises
  ``AttributeError`` or ``TypeError``. (Of two empty fields ``False <= False`` is true and
  ``False - False`` is ``0``: mypy reports the pairs of a value and ``False``, which
  raise, and none for two ``False``.)
* it is the argument itself (its index), also as an arm of a conditional expression or
  the right operand of ``and`` / ``or`` that is the argument. The caller types it as set
  where the assertion is one ``unittest`` defines whose parameter does not take
  ``False``: its own code raises or fails on it (``assertIn`` tests ``member not in
  container``, ``assertRegex`` searches the text).

Not where the value is tested or compared (``not x.name``, ``x.name == False``, the left
operand of ``and`` / ``or``, a condition): that is about the field being empty and
raises nothing. Nor where it is handed on: an argument of another call (``len(x.name)``:
what the function does with ``False`` is its own business), an item of a display, the
value ``:=`` binds. Nor inside a lambda or a generator expression: they are expressions of
the function's body that are handed on and run later, if at all, so an assertion inside
one is not looked at either. A nested ``def`` is checked as a function of its own, and
what calls it is around the assertion (``docs/not-implemented.md``).
"""

from __future__ import annotations

from mypy.nodes import (
    AssignmentExpr,
    CallExpr,
    ComparisonExpr,
    ConditionalExpr,
    DictExpr,
    DictionaryComprehension,
    Expression,
    FuncItem,
    GeneratorExpr,
    IndexExpr,
    LambdaExpr,
    ListComprehension,
    ListExpr,
    MemberExpr,
    OpExpr,
    RevealExpr,
    SetComprehension,
    SetExpr,
    SliceExpr,
    StarExpr,
    TupleExpr,
    UnaryExpr,
)
from mypy.server.subexpr import get_subexpressions

__all__ = ["RAISES", "Reads", "assertion_reads"]

PREFIX = "assert"
ORDERING = frozenset({"<", "<=", ">", ">="})  # ``False < "x"`` raises, ``False == "x"`` does not
MEMBERSHIP = frozenset({"in", "not in"})
RAISES = -1
"""The use of an expression where ``False`` raises (an argument's index otherwise)."""

Reads = dict[MemberExpr, tuple[CallExpr, int]]
"""A read an assertion uses: the call, and ``RAISES`` or the index of the argument it is."""


def assertion_reads(function: FuncItem) -> Reads:
    """The member expressions that the assertions of a function use."""
    nodes = get_subexpressions(function)
    at_once = {
        node.generator for node in nodes if isinstance(node, ListComprehension | SetComprehension)
    }
    delayed = {
        inner
        for node in nodes
        if isinstance(node, LambdaExpr | GeneratorExpr) and node not in at_once
        for inner in get_subexpressions(node)
    }
    found: Reads = {}
    for call in nodes:
        if (
            isinstance(call, CallExpr)
            and isinstance(call.callee, MemberExpr)
            and call.callee.name.startswith(PREFIX)
            and call not in delayed
        ):
            for index, (argument, use) in enumerate(_arguments(call)):
                _collect(argument, index if use is None else use, call, found)
    return found


def _arguments(call: CallExpr) -> list[tuple[Expression, int | None]]:
    """The arguments of a call, each with its use when the call itself uses it: ``*x``, ``**x``."""
    return [
        (argument, RAISES if kind.is_star() else None)
        for argument, kind in zip(call.args, call.arg_kinds, strict=True)
    ]


def _collect(node: Expression, use: int | None, call: CallExpr, found: Reads) -> None:
    """Add the member expressions of an expression that the assertion uses.

    Args:
        node: The expression.
        use: How its value is used: ``RAISES``, the index of the argument it is, or
            ``None`` (tested, compared or handed on).
        call: The assertion.
        found: Where to add them.
    """
    if isinstance(node, MemberExpr) and use is not None:
        found[node] = (call, use)
    for part, part_use in _parts(node, use):
        _collect(part, part_use, call, found)


def _parts(node: Expression, use: int | None) -> list[tuple[Expression, int | None]]:
    """The expressions an expression evaluates itself, each with how its value is used."""
    if isinstance(node, MemberExpr | StarExpr):
        return [(node.expr, RAISES)]
    if isinstance(node, IndexExpr):
        return [(node.base, RAISES), (node.index, None)]
    if isinstance(node, OpExpr):
        if node.op in {"and", "or"}:
            return [(node.left, None), (node.right, use)]  # the left one is tested
        return [(node.left, RAISES), (node.right, RAISES)]
    if isinstance(node, ComparisonExpr):
        uses: list[int | None] = [None] * len(node.operands)
        for index, operator in enumerate(node.operators):
            if operator in ORDERING:
                uses[index] = uses[index + 1] = RAISES
            elif operator in MEMBERSHIP:
                uses[index + 1] = RAISES
        return list(zip(node.operands, uses, strict=True))
    if isinstance(node, ConditionalExpr):
        return [(node.cond, None), (node.if_expr, use), (node.else_expr, use)]
    if isinstance(node, CallExpr):
        if isinstance(node.analyzed, RevealExpr):  # ``reveal_type(x)`` is ``x``
            return [(argument, use) for argument in node.args]
        return [(node.callee, None), *_arguments(node)]
    if isinstance(node, ListComprehension | SetComprehension):
        return _comprehension(node.generator)
    if isinstance(node, DictionaryComprehension):
        return _comprehension(node)
    return [(part, None) for part in _held(node)]


def _comprehension(
    node: GeneratorExpr | DictionaryComprehension,
) -> list[tuple[Expression, int | None]]:
    """What a comprehension iterates (``False`` there raises), tests and gives."""
    if isinstance(node, GeneratorExpr):
        values = [node.left_expr]
    else:
        values = [*([node.key] if node.key is not None else []), node.value]  # ``{**x for ...}``
    conditions = [test for tests in node.condlists for test in tests]
    return [
        *((sequence, RAISES) for sequence in node.sequences),
        *((part, None) for part in (*conditions, *values)),
    ]


def _held(node: Expression) -> list[Expression]:
    """The expressions an expression keeps, tests or binds: their value is not used."""
    if isinstance(node, ListExpr | TupleExpr | SetExpr):
        return list(node.items)
    if isinstance(node, DictExpr):
        return [item for pair in node.items for item in pair if item is not None]
    if isinstance(node, AssignmentExpr | UnaryExpr):
        return [node.value if isinstance(node, AssignmentExpr) else node.expr]
    if isinstance(node, SliceExpr):
        return [part for part in (node.begin_index, node.end_index, node.stride) if part]
    return []
