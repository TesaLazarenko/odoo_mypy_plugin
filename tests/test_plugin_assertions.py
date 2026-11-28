"""A field the arguments of a ``unittest`` assertion use reads as set (odoo_typing.asserted)."""

from __future__ import annotations

from conftest import RunMypy

T_BASE = """
from odoo import fields, models

class Order(models.Model):
    _name = "t.order"

    name = fields.Char()
    day = fields.Datetime()
    state = fields.Selection([("draft", "Draft"), ("done", "Done")])
    ref = fields.Reference([("t.order", "Order")])
"""

USES = """
from datetime import timedelta
from typing import Any, Self

from odoo import models
from odoo.tests import TransactionCase

class Order(models.Model):
    _inherit = "t.order"

class Checker:
    def assertNamed(self, text: str) -> None:
        pass

    def checked(self, order: Order) -> None:
        self.assertNamed(order.name.strip())

class TestOrder(TransactionCase):
    assertShown = staticmethod(print)

    def one(self) -> Order:
        raise NotImplementedError

    def test_uses(self) -> None:
        self.assertEqual(self.one().name.upper(), "X")
        self.assertEqual(self.one().name[0], self.one().name[1:])
        self.assertEqual(self.one().day + timedelta(days=1), "x" + self.one().name)
        self.assertTrue("x" in self.one().name)
        self.assertTrue(self.one().day < self.one().day)
        self.assertEqual([*self.one().name], [c for c in self.one().name])
        self.assertEqual({c for c in self.one().name}, {c: 1 for c in self.one().name})
        self.assertEqual(max(*self.one().name), "x")
        self.assertEqual([o.name.upper() for o in self.one()], [])
        self.assertEqual(len(self.one().name.strip()), 1, msg=self.one().name + "!")
        self.assertEqual({"k": self.one().name.upper()}, {})
        self.assertEqual((upper := self.one().name.upper()), -len(self.one().name.strip()))
        self.assertEqual("abc"[self.one().name.index("a"):], upper)
        self.assertNamed(self.one().name.strip())
        self.assertRaises(ValueError, int, self.one().name.strip())
        self.assertEqual(self.one().ref.id, 1)
        self.one().name.upper()

    def test_arguments(self) -> None:
        self.assertIn("x", self.one().name)
        self.assertNotIn("x", self.one().name)
        self.assertRegex(self.one().name, "x")
        self.assertRegex(expected_regex="x", text=self.one().name)
        self.assertRegex("abc", self.one().name)
        self.assertCountEqual(self.one().name, "x")
        self.assertIn("x", *self.one().name)
        self.assertIn("x", self.one().name if self.one().day else "y")
        self.assertIn("x", self.one().name.strip() or self.one().name)
        self.assertIn("x", reveal_type(self.one().name))
        self.assertEqual(reveal_type(self.one().name), False)
        self.assertTrue(reveal_type(self.one().day), msg=reveal_type(self.one().name))
        self.assertShown(reveal_type(self.one().name))
        self.assertNamed(self.one().name)
        with self.assertLogs(self.one().name):
            pass
        self.assertGreater(self.one().day, self.one().day)
        self.assertIn("x", self.one().name, "m", self.one().name)
        self.assertIn("x", container=self.one().name, nope=self.one().name)

    def test_handed_on(self, case: Any) -> None:
        self.assertEqual(len(self.one().name), 1)
        self.assertTrue(self.one().filtered(lambda o: o.name.startswith("x")))
        self.assertTrue(all(o.name.isdigit() for o in self.one()))
        self.assertEqual([self.one().name], {"k": reveal_type(self.one().name)})
        self.assertEqual({"a": 1}[self.one().name], 1)
        self.assertTrue(self.one().name in self.one().name)
        self.assertRaises(AttributeError, lambda: self.one().name.upper())
        with self.assertRaises(AttributeError):
            self.one().name.upper()
        self.assertTrue(any(self.assertIn("x", o.name) for o in self.one()))
        self.subTest(msg=self.one().name.upper())
        self.checked(self.one().name)
        case.assertIn("x", self.one().name.upper())

    def test_nested(self) -> None:
        def inner() -> None:
            self.assertIn("x", self.one().name)
        inner()
        [self.assertIn("x", o.name) for o in self.one()]

    def checking(self: Self, order: Order) -> Self:
        self.assertIn("x", order.name)
        return self

    def test_proved(self) -> None:
        order = self.one()
        reveal_type(order.name)
        self.assertTrue("x" in order.name)
        reveal_type(order.name)

    def test_not_reported(self) -> None:
        self.assertTrue(self.one().day <= self.one().day)
        with self.assertRaises(TypeError):
            self.assertIn("x", self.one().name)

        def label(text: str) -> str:
            return text

        self.assertEqual(label(self.one().name * 2), "xx")
        try:
            self.assertIn("x", self.one().name)
        except Exception:
            pass
        self.assertFalse(self.one().day - self.one().day)

        def check() -> None:
            self.assertIn("x", self.one().name)

        self.assertRaises(TypeError, check)

    def checked(self, text: str) -> None:
        pass

    def assertNamed(self, text: str) -> None:
        pass
"""

TESTED = """
from odoo import models
from odoo.tests import TransactionCase

class Order(models.Model):
    _inherit = "t.order"

class TestOrder(TransactionCase):
    def one(self) -> Order:
        raise NotImplementedError

    def test_compared(self) -> None:
        self.assertTrue(self.one().name == False)
        self.assertTrue(self.one().name is not False)
        self.assertTrue(self.one().name in (False, None))
        self.assertTrue(False in (self.one().name, self.one().name.upper()))
        self.assertTrue((self.one().name, self.one().day) == (False, False))
        self.assertEqual(self.one().name != False, True)

    def test_truth(self) -> None:
        self.assertTrue(self.one().day)
        self.assertTrue(msg="m", expr=self.one().day)
        self.assertFalse(self.one().day)
        self.assertTrue(bool(self.one().day))
        self.assertEqual(not self.one().day, True)
        self.assertEqual(self.one().state or "none", "none")
        self.assertEqual(self.one().day and self.one().day.year, 2026)
        self.assertEqual(1 if self.one().day else 2, 1)
        self.assertEqual([o.id for o in self.one() if o.day], [])
        self.assertEqual({o.id: 1 for o in self.one() if o.day}, {})
        self.assertTrue(all(o.id for o in self.one() if o.day))
        self.assertTrue(self.one().name and self.one().day)
        self.assertTrue(self.one().day if self.one().name else self.one().day)
        self.assertEqual(self.one().day.year if self.one().name else 0, 2026)
        self.assertIn("x", self.one().name.strip() and self.one().name)

    def test_bound(self) -> None:
        self.assertIn("x", (name := self.one().name) or "y")
        reveal_type(name)

    def test_always_true(self) -> None:
        self.assertTrue(self.one().day.date())
"""


def _brief(messages: list[str]) -> list[str]:
    """Each revealed type in full; of an error, its line and code (the text varies with mypy)."""
    return [
        message
        if ": note: " in message
        else f"{message.split(':')[0]}: {message.rsplit('  [', 1)[1].removesuffix(']')}"
        for message in messages
        if ": error: " in message or "Revealed type" in message
    ]


def test_a_field_an_assertion_uses_reads_as_set(run_mypy: RunMypy) -> None:
    """``self.assertIn("x", order.name)``: an empty ``name`` fails the test there."""
    result = run_mypy(
        {
            "t_base": {"models.py": T_BASE},
            "t_use": {"depends": ["t_base"], "models.py": USES},
        },
        check=["t_use"],
    )

    assert _brief(result.messages("t_use/models.py")) == [
        "16: union-attr",  # an ``assert...`` method of a class that is no ``unittest.TestCase``
        "41: union-attr",  # outside an assertion
        '53: note: Revealed type is "str"',  # the container of ``assertIn``
        # the argument itself where the parameter takes ``False``: ``assertEqual``,
        # ``assertTrue`` and its ``msg``; and of an ``assert...`` attribute that is no method
        '54: note: Revealed type is "str | Literal[False]"',
        '55: note: Revealed type is "datetime.datetime | Literal[False]"',
        '55: note: Revealed type is "str | Literal[False]"',
        '56: note: Revealed type is "str | Literal[False]"',
        "57: arg-type",  # an ``assertNamed`` the test class defines
        "58: arg-type",  # ``assertLogs`` gives a context manager
        "60: misc",  # ``assertGreater`` is overloaded: no one parameter to read
        "61: call-arg",  # an argument too many, a keyword the assertion has not
        "62: call-arg",
        # handed on: an argument of another call, a lambda, a generator, an item of a
        # display, an index, the left operand of ``in``
        "65: arg-type",
        "66: union-attr",
        "67: union-attr",
        '68: note: Revealed type is "str | Literal[False]"',
        "69: index",
        "70: operator",
        # ``assertRaises`` is given a lambda, and its ``with`` block is no argument
        "71: union-attr",
        "73: union-attr",
        # an assertion inside a generator expression is not looked at
        "74: func-returns-value",
        "74: arg-type",
        "75: union-attr",  # ``subTest`` is no assertion
        "76: arg-type",  # nor a method of the test
        "77: union-attr",  # a receiver that is no ``TestCase``
        "83: func-returns-value",  # one inside a list comprehension is: no ``arg-type``
        '91: note: Revealed type is "str | Literal[False]"',
        # ``self.assertTrue("x" in order.name)`` passed: mypy narrows by its ``assert``
        '93: note: Revealed type is "str"',
        # Lines 96-112 are not reported though nothing fails there when the fields are
        # empty (docs/not-implemented.md): ``False <= False``, an assertion whose exception
        # the test expects (under ``with self.assertRaises``, ``try``/``except`` and in a
        # function given to ``assertRaises``), ``False * 2`` handed on, ``False - False``.
    ]


def test_a_field_an_assertion_tests_keeps_false(run_mypy: RunMypy) -> None:
    """``self.assertTrue(order.name == False)``: the test is about the field being empty.

    Typed as set, each line would be an error of the flags given: a comparison of types
    that never meet, an operand never evaluated, a value always true.
    """
    result = run_mypy(
        {
            "t_base": {"models.py": T_BASE},
            "t_use": {"depends": ["t_base"], "models.py": TESTED},
        },
        check=["t_use"],
        flags=[
            "--strict-equality",
            "--warn-unreachable",
            "--enable-error-code=truthy-bool",
            "--enable-error-code=redundant-expr",
        ],
        options="literal_selection = true",
    )

    assert _brief(result.messages("t_use/models.py")) == [
        '39: note: Revealed type is "str | Literal[False]"',  # ``:=``
        # ``order.day.date()`` is used, and the ``assert`` that follows ``assertTrue`` tests
        # a ``date``: always true, as mypy says of one of a required field
        "42: truthy-bool",
    ]
