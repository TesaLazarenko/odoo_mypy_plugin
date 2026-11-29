"""``groups.get(key)`` of a key ``grouped`` gave: the ``for`` goes through its values.

``by_format = pickings.grouped(lambda p: p.picking_type_id.label_format)``, then ``for
label_format in pickings.picking_type_id.mapped("label_format"): by_format.get(label_format)``:
``grouped`` makes a key of the value of its key for each record of ``pickings`` (a field
name reads that field, ``itemgetter``), and ``mapped`` goes through the same path from the
same records, so each value of the loop is one of those keys and ``get`` finds records.
``dict.get`` is declared ``V | None``; :func:`grouped_key` says when the ``None`` cannot be.

It holds when:

* the statement right before the ``for`` binds the dict, ``groups = records.grouped(key)``,
  with ``records`` a name and ``key`` a field name or ``lambda r: r.a.b``;
* the ``for`` binds a name to each of ``records.a.mapped("b")`` (``records.mapped("a.b")``,
  ``records.a.b``...), the same path as the key, and its body binds neither that name
  nor the dict, and reads the dict only by ``get``;
* no function defined in the function (a ``def``, a ``lambda`` but the key) uses the
  dict but by ``get``, and no ``def`` there uses the name: a closure called in the body
  may change them (``groups.clear()``, ``nonlocal name``);
* the call is ``groups.get(name)`` in the body, not in a lambda, a generator, or a list
  or set comprehension there (mypy wraps those around a generator; a lambda or a
  generator may run later), and the path follows ``Many2one`` fields (checked by the
  caller, :meth:`odoo_typing.hooks.recordsets.RecordsetHooks.grouped_get`).

A ``Many2one`` step gives one record or none for each record, so a value of the loop is
the value of the key of some record. A ``One2many`` or ``Many2many`` one gives several:
the key is all of them, and the loop goes through them one by one.
"""

from __future__ import annotations

from dataclasses import dataclass

from mypy.nodes import (
    ARG_POS,
    LDEF,
    AssignmentStmt,
    Block,
    CallExpr,
    Expression,
    ForStmt,
    FuncItem,
    GeneratorExpr,
    LambdaExpr,
    MemberExpr,
    NameExpr,
    Node,
    ReturnStmt,
    Statement,
    StrExpr,
    Var,
)
from mypy.server.subexpr import get_subexpressions

from odoo_typing.rebound import function_bindings, functions, nested_blocks, walrus_targets

__all__ = ["GroupedKey", "grouped_key"]

GET = "get"
GROUPED = "grouped"
MAPPED = "mapped"


@dataclass(frozen=True)
class GroupedKey:
    """What a ``get`` of a key ``grouped`` gave goes through.

    Attributes:
        records: The name of the records ``grouped`` and the ``for`` start from.
        path: The fields the key and the ``for`` follow from them.
        mapped: Whether the ``for`` goes through ``mapped(...)``: through the values of
            the last field; else through records, those of the path.
    """

    records: NameExpr
    path: tuple[str, ...]
    mapped: bool


def grouped_key(function: FuncItem, call: CallExpr) -> GroupedKey | None:
    """The records and path of ``groups.get(name)`` when the name is a key of ``groups``.

    See the module docstring; ``None`` when the code is not of that form.
    """
    callee = call.callee
    if (
        not isinstance(callee, MemberExpr)
        or callee.name != GET
        or call.arg_kinds != [ARG_POS]
        or not isinstance(callee.expr, NameExpr)
        or not isinstance(key := call.args[0], NameExpr)
    ):
        return None
    groups, name = _local(callee.expr), _local(key)
    if groups is None or name is None:
        return None
    found = _loop_after(function.body, call, name)
    if found is None:
        return None
    loop, before = found
    grouped = _grouped(before, groups)
    if grouped is None:
        return None
    records, path = grouped
    iterated = _iterated(loop.expr)
    if iterated is None or iterated[0].node is not records.node or iterated[1] != path:
        return None
    if not _reads_only(loop, call, groups, name, function):
        return None
    if _closed_over(function, groups, name, before):
        return None
    return GroupedKey(records, path, iterated[2])


def _local(node: NameExpr) -> Var | None:
    """The variable of a name that is a local of the function."""
    variable = node.node
    return variable if isinstance(variable, Var) and node.kind == LDEF else None


def _loop_after(block: Block, call: CallExpr, name: Var) -> tuple[ForStmt, Statement] | None:
    """The innermost ``for`` binding the name around the call, and the statement before it.

    The statements around the call are followed down from the function's body; a
    ``for`` that is the first statement of its block has none before it.
    """
    found: tuple[ForStmt, Statement] | None = None
    current: Block | None = block
    while current is not None:
        holding = [
            (number, statement)
            for number, statement in enumerate(current.body)
            if _holds(statement, call)
        ]
        if not holding:
            break
        number, statement = holding[0]
        if (
            isinstance(statement, ForStmt)
            and isinstance(statement.index, NameExpr)
            and statement.index.node is name
            and _holds(statement.body, call)
        ):
            found = (statement, current.body[number - 1]) if number else None
        current = next((each for each in nested_blocks(statement) if _holds(each, call)), None)
    return found


def _grouped(statement: Statement, groups: Var) -> tuple[NameExpr, tuple[str, ...]] | None:
    """``groups = records.grouped("a")`` / ``grouped(lambda r: r.a.b)``: the records, the path."""
    if (
        not isinstance(statement, AssignmentStmt)
        or len(statement.lvalues) != 1
        or not isinstance(target := statement.lvalues[0], NameExpr)
        or target.node is not groups
        or not isinstance(value := statement.rvalue, CallExpr)
        or not isinstance(value.callee, MemberExpr)
        or value.callee.name != GROUPED
        or len(value.args) != 1
        or value.arg_kinds != [ARG_POS]
        or not isinstance(records := value.callee.expr, NameExpr)
        or records.node is groups
    ):
        return None
    key = value.args[0]
    if isinstance(key, StrExpr):
        # ``itemgetter(key)``: ``record[key]`` reads one field, not a path.
        return (records, (key.value,)) if key.value and "." not in key.value else None
    if (
        not isinstance(key, LambdaExpr)
        or len(key.arguments) != 1
        or key.arg_kinds != [ARG_POS]
        or len(key.body.body) != 1
        or not isinstance(returned := key.body.body[0], ReturnStmt)
        or returned.expr is None
    ):
        return None
    chain = _chain(returned.expr)
    if chain is None or chain[0].node is not key.arguments[0].variable or not chain[1]:
        return None
    return records, chain[1]


def _iterated(expression: Expression) -> tuple[NameExpr, tuple[str, ...], bool] | None:
    """``records.a.mapped("b.c")`` / ``records.a.b``: the records, the path, whether ``mapped``."""
    if isinstance(expression, CallExpr):
        callee = expression.callee
        if (
            not isinstance(callee, MemberExpr)
            or callee.name != MAPPED
            or expression.arg_kinds != [ARG_POS]
            or not isinstance(argument := expression.args[0], StrExpr)
            or not argument.value
        ):
            return None
        chain = _chain(callee.expr)
        if chain is None:
            return None
        return chain[0], chain[1] + tuple(argument.value.split(".")), True
    chain = _chain(expression)
    if chain is None or not chain[1]:
        return None
    return chain[0], chain[1], False


def _chain(expression: Expression) -> tuple[NameExpr, tuple[str, ...]] | None:
    """``name.a.b``: the name and the attributes read off it."""
    names: list[str] = []
    while isinstance(expression, MemberExpr):
        names.append(expression.name)
        expression = expression.expr
    if not isinstance(expression, NameExpr):
        return None
    return expression, tuple(reversed(names))


def _reads_only(loop: ForStmt, call: CallExpr, groups: Var, name: Var, function: FuncItem) -> bool:
    """Whether the body of the ``for`` keeps the dict and the name as they are at the call.

    The dict is read only by ``get`` (no ``groups.pop(...)``, no ``del``, no binding),
    the name is bound only by the ``for``, and the call runs in the pass that read it:
    not in a lambda, a generator, or a list or set comprehension of the body.
    """
    nodes = get_subexpressions(loop.body)
    receivers = _get_receivers(nodes, groups)
    if any(
        isinstance(node, NameExpr) and node.node is groups and id(node) not in receivers
        for node in nodes
    ):
        return False
    bindings = function_bindings(function)
    if name in bindings.excluded:
        return False  # also ``except ... as name`` or a ``case`` capture
    bound = [each for each, _ in bindings.names.get(name, [])]
    bound += [each for each in bindings.augmented if isinstance(each, NameExpr)]
    bound += walrus_targets(function)
    if any(
        each.node is name and each is not loop.index and _holds(loop.body, each) for each in bound
    ):
        return False
    # A function of the body (``lambda: groups.get(name)``) or a generator may run after the
    # pass, when the dict or the name holds another value (a list or set comprehension is
    # a generator too in mypy's tree). A ``def`` there is checked as a function of its own,
    # whose body holds no ``for``.
    return not any(
        isinstance(node, LambdaExpr | GeneratorExpr)
        and any(each is call for each in get_subexpressions(node))
        for node in nodes
    )


def _closed_over(function: FuncItem, groups: Var, name: Var, grouped: Statement) -> bool:
    """Whether a function defined in the function may change the dict or the name.

    A closure called in the body of the ``for`` (``def drop(): groups.clear()``, ``def
    other(): nonlocal name; name = ...``) changes them though the body does not: any
    ``def`` that uses the name, and any ``def`` or ``lambda`` (but the key of ``grouped``)
    that uses the dict other than by ``get``.
    """
    value = grouped.rvalue if isinstance(grouped, AssignmentStmt) else None
    key = value.args[0] if isinstance(value, CallExpr) and value.args else None
    lambdas = [
        node
        for node in get_subexpressions(function)
        if isinstance(node, LambdaExpr) and node is not key
    ]
    for inner in [*functions(function.body.body), *lambdas]:
        nodes = get_subexpressions(inner)
        receivers = _get_receivers(nodes, groups)
        for node in nodes:
            if not isinstance(node, NameExpr):
                continue
            if node.node is groups and id(node) not in receivers:
                return True
            if node.node is name and not isinstance(inner, LambdaExpr):
                return True
    return False


def _get_receivers(nodes: list[Expression], groups: Var) -> set[int]:
    """The names of the dict that are the receiver of a ``get`` call."""
    return {
        id(node.callee.expr)
        for node in nodes
        if isinstance(node, CallExpr)
        and isinstance(node.callee, MemberExpr)
        and node.callee.name == GET
        and isinstance(node.callee.expr, NameExpr)
        and node.callee.expr.node is groups
    }


def _holds(node: Node, expression: Expression) -> bool:
    """Whether the source of a statement or block holds an expression."""
    end = (node.end_line or node.line, node.end_column if node.end_column is not None else 10**9)
    return (node.line, node.column) <= (expression.line, expression.column) <= end
