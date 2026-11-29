"""``env.registry["m"]`` / ``self.pool["m"]`` is the class of model ``m``'s records.

And a variable bound to ``isinstance(x, C)`` narrows ``x`` where a test reads it
(odoo_typing.conditions).
"""

from __future__ import annotations

import pytest
from conftest import RunMypy

T_BASE = """
from odoo import fields, models

class Mixin(models.AbstractModel):
    _name = "t.mixin"
    _description = "Mixin"

    code = fields.Char()

    label = fields.Char(compute="_compute_label")
    named = fields.Char(related="code")

    def _mix(self) -> int:
        return 1

    def _compute_label(self) -> None:
        pass

class Thread(models.AbstractModel):
    _name = "t.thread"
    _description = "Thread"

class Doc(models.Model):
    _name = "t.doc"
    _description = "Doc"
    _inherit = ["t.thread", "t.mixin"]

class Note(models.Model):
    _name = "t.note"
    _description = "Note"
"""

REGISTRY = """
from odoo import models

class Thread(models.AbstractModel):
    _inherit = "t.thread"

    def narrowed(self, other: models.BaseModel, name: str) -> None:
        reveal_type(self.env.registry["t.mixin"])
        reveal_type(self.pool["t.doc"])
        self.env.registry["t.nope"]._mix()
        self.env.registry[name]._mix()
        if isinstance(self, self.env.registry["t.mixin"]):
            reveal_type(self._mix())
            reveal_type(self.code)
        if isinstance(other, self.pool["t.mixin"]):
            reveal_type(other)
        if not isinstance(other, self.pool["t.mixin"]):
            return
        reveal_type(other)
        note = self.env["t.note"]
        note.write({"nope": 1})
        if isinstance(note, self.env.registry["t.mixin"]):
            reveal_type(note)
            note.write({"nope": 1})

    def flag(self, rec: models.BaseModel, other: models.BaseModel) -> None:
        enabled = isinstance(self, self.env.registry["t.mixin"])
        if not enabled:
            return
        reveal_type(self._mix())
        both = rec and isinstance(rec, self.pool["t.mixin"])
        if both:
            reveal_type(rec)
        classes = self.pool["t.mixin"]
        found = isinstance(other, classes)
        if found:
            reveal_type(other)

    def flag_lost(self, rec: models.BaseModel, other: models.BaseModel, name: str) -> None:
        mixed = isinstance(rec, self.pool["t.mixin"])
        rec = other
        if mixed:
            rec._mix()
        classes = self.pool["t.mixin"]
        found = isinstance(other, classes)
        classes = self.pool["t.thread"]
        if found:
            other._mix()
        named = isinstance(other, self.pool[name])
        if named:
            other._mix()

    def outside(self, other: models.BaseModel) -> None:
        if "t.extra" in self.env:
            reveal_type(self.env.registry["t.mixin"])
            if isinstance(other, self.pool["t.mixin"]):
                other.extra

    def field_object(self) -> None:
        self.pool["t.mixin"].code.string
        if self.pool["t.mixin"].label.compute:
            reveal_type(self.pool["t.mixin"].label.store)
"""

EXTRA = """
from odoo import fields, models

class Extra(models.Model):
    _name = "t.extra"
    _description = "Extra"

class Mixin(models.AbstractModel):
    _inherit = "t.mixin"

    extra = fields.Char()
"""

REGISTRY_MESSAGES = [
    '8: note: Revealed type is "type[t_base.models.Mixin]"',
    '9: note: Revealed type is "type[t_use.models.<subclass of "t.doc" seen from "t_use">]"',
    '10: error: "type[BaseModel]" has no attribute "_mix"  [attr-defined]',
    '11: error: "type[BaseModel]" has no attribute "_mix"  [attr-defined]',
    '13: note: Revealed type is "int"',
    '14: note: Revealed type is "str | Literal[False]"',
    '16: note: Revealed type is "t_base.models.Mixin"',
    '19: note: Revealed type is "t_base.models.Mixin"',
    '21: error: Odoo model "t.note" has no field "nope"  [odoo-vals-key]',
    # Records of two models: checked as of neither (docs/not-implemented.md).
    '23: note: Revealed type is "t_use.models.<subclass of "t_base.models.Note" and '
    '"t_base.models.Mixin">"',
    '30: note: Revealed type is "int"',
    '33: note: Revealed type is "t_base.models.Mixin"',
    '37: note: Revealed type is "t_base.models.Mixin"',
    '43: error: "BaseModel" has no attribute "_mix"  [attr-defined]',
    '48: error: "BaseModel" has no attribute "_mix"  [attr-defined]',
    '51: error: "BaseModel" has no attribute "_mix"  [attr-defined]',
    # A line that runs with t_extra, which extends t.mixin: ``Any``, as ``env["t.mixin"]``.
    '55: note: Revealed type is "Any"',
    # The field object read off the class has the definition's ``compute``: not ``None``.
    '62: note: Revealed type is "bool"',
]

ALIASES = """
import json

from typing_extensions import TypeIs

class Shape:
    pass

class Round(Shape):
    radius = 1

def kept(value: int | str, shape: Shape) -> None:
    is_str = isinstance(value, str)
    if is_str:
        reveal_type(value)
    if not isinstance(shape, Round) or not is_str:
        return
    round_ = isinstance(shape, Round)
    while round_:
        reveal_type(shape.radius)
        break

def lost(value: int | str, shape: Shape, other: Shape) -> None:
    is_str = isinstance(value, str)
    value = 1
    if is_str:
        reveal_type(value)
    kind = Round
    round_ = isinstance(shape, kind)
    kind = Shape
    if round_:
        shape.radius
    by_call = isinstance(shape, type(other))
    if by_call:
        reveal_type(shape)
    missing = isinstance(value)  # type: ignore[call-arg]
    if missing:
        reveal_type(value)
    guarded = is_round(shape, other)
    if guarded:
        shape.radius

def is_round(shape: Shape, other: object) -> TypeIs[Round]:
    return isinstance(shape, Round)

class Counted:
    def __get__(self, record: object, owner: object) -> int:
        return 1

class Holder:
    counted = Counted()
    size = staticmethod(len)

def descriptors() -> None:
    reveal_type(Holder.counted)
    reveal_type(Holder.size("x"))

class Kinds:
    round = Round

def made(text: str, holder: object, attribute: str, shape: Shape) -> None:
    loaded = isinstance(json.loads(text), dict)
    if loaded:
        pass
    named = isinstance(getattr(holder, attribute, ""), str)
    if named:
        pass
    kind = isinstance(shape, Kinds.round)
    Kinds.round = Round
    if kind:
        shape.radius
    kept = isinstance(shape, Kinds.round)
    if kept:
        reveal_type(shape.radius)
"""

ALIASES_MESSAGES = [
    '15: note: Revealed type is "str"',
    '20: note: Revealed type is "int"',
    '27: note: Revealed type is "int"',
    '32: error: "Shape" has no attribute "radius"  [attr-defined]',
    '35: note: Revealed type is "t_use.models.Shape"',
    '38: note: Revealed type is "int"',
    '41: error: "Shape" has no attribute "radius"  [attr-defined]',
    # A descriptor that is no field, read off its class: what its ``__get__`` gives.
    '55: note: Revealed type is "int"',
    '56: note: Revealed type is "int"',
    '71: error: "Shape" has no attribute "radius"  [attr-defined]',
    '74: note: Revealed type is "int"',
]


CLASS_READS = """
from odoo import fields, models

class Thread(models.AbstractModel):
    _inherit = "t.thread"

    local = fields.Char(compute="_compute_local")

    def _compute_local(self) -> None:
        pass

    def reads(self) -> None:
        type(self.env["t.mixin"]).code.string
        field = type(self.env["t.mixin"]).label
        if field.compute:
            reveal_type(field.store)
        related = type(self.env["t.mixin"]).named
        if related.compute:  # set by the setup of a related field
            reveal_type(related.store)
        if Thread.local.compute:  # the class by its name
            reveal_type(Thread.local.store)
"""


def test_a_field_read_off_a_model_class_is_the_field_object(run_mypy: RunMypy) -> None:
    """``Field.__get__`` gives the field for no record; its attributes hold the definition's.

    ``compute`` is a literal of the definition (``label``), set by the setup of a related
    field (``named``: ``Any`` where Odoo 17-18 declare ``None``), or the class's own
    (``Thread.local``, the class by its name): each ``if`` is reachable.
    """
    result = run_mypy(
        {
            "t_base": {"models.py": T_BASE},
            "t_use": {"models.py": CLASS_READS, "depends": ["t_base"]},
        },
    )
    assert result.messages("t_use/models.py") == [
        '16: note: Revealed type is "bool"',
        '19: note: Revealed type is "bool"',
        '21: note: Revealed type is "bool"',
    ]


TEST_CASE = """
from odoo.tests import TransactionCase

class TestRegistry(TransactionCase):
    def test_registry(self) -> None:
        reveal_type(self.registry["t.mixin"])
"""


def test_a_test_case_reads_the_registry_class_but_on_odoo_17(
    run_mypy: RunMypy, odoo_version: int
) -> None:
    """``BaseCase.registry`` is declared on Odoo 17 too, but ``__getitem__`` is unannotated."""
    result = run_mypy(
        {
            "t_base": {"models.py": T_BASE},
            "t_test": {"models.py": TEST_CASE, "depends": ["t_base"]},
        },
        check=["t_test"],
    )
    revealed = "Any" if odoo_version == 17 else "type[t_base.models.Mixin]"
    assert result.messages("t_test/models.py") == [f'6: note: Revealed type is "{revealed}"']


def test_the_registry_gives_the_class_of_a_models_records(
    run_mypy: RunMypy, odoo_version: int
) -> None:
    if odoo_version == 17:
        pytest.skip("Odoo 17 leaves Registry.__getitem__ unannotated (the test above)")
    result = run_mypy(
        {
            "t_base": {"models.py": T_BASE},
            "t_use": {"models.py": REGISTRY, "depends": ["t_base"]},
            "t_extra": {"models.py": EXTRA, "depends": ["t_base"]},
        },
    )
    assert result.messages("t_use/models.py") == REGISTRY_MESSAGES


def test_a_variable_bound_to_isinstance_narrows_where_tested(run_mypy: RunMypy) -> None:
    result = run_mypy({"t_use": {"models.py": ALIASES}}, check=["t_use"])
    assert result.messages("t_use/models.py") == ALIASES_MESSAGES
