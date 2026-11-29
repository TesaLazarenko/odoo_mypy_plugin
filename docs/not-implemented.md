# What the plugin leaves as an error, and why

Errors that mypy with the plugin reports on Odoo's own code and that no rule removes,
with the reason: what Odoo does, and why a rule would be wrong or cannot be derived from
Odoo's code. The examples are of Odoo 18, the 36 addons of the benchmark's `big` profile.
An entry whose reason stops holding is work to do, not a limit.

The file is filled as the errors are gone through. An error that is in none of its
entries is not a limit: it is not looked at yet (see "Not gone through yet" at the end).

## Errors that are right

### A field that Odoo itself leaves empty is read as if it had a value

`leave.date_from.date()` (`hr_holidays/models/hr_employee_base.py:221`),
`", ".join(partners.mapped("name"))` (`survey/wizard/survey_invite.py:142`),
`self.env[message.model]` (`mail/models/mail_message.py:956`), `line.name[:64]`
(`purchase_stock/models/account_invoice.py:71`): the largest group of the errors that
only the plugin reports. This entry holds for the reads that no guard written by Odoo
covers, as on the lines named here; the reads of the group that sit under such a guard
are not gone through yet (listed at the end) and may need a rule.

- The field is not `required`, no `_parent_store` or log-access rule fills it, and its
  compute method does not give every record a value. `hr.leave.date_from` is assigned
  `False` by its own compute method (`hr_holidays/models/hr_leave.py:292`);
  `res.partner.name` is required only by a Python constraint for some partner types.
- At run time the read gives `False`, and `False.date()`, `", ".join([False])`,
  `env[False]` raise. Whether a record with the empty value reaches the line depends on
  the data, which no static rule sees.
- A rule that read such fields without `False` would hide the same error in the code of
  an addon author, which is what the plugin is for. The rules that do remove `False`
  each rest on something Odoo guarantees: `required`, a domain or `filtered("field")`
  that selected the records, a compute method that assigns a string on every path.

### An empty `Reference` is read as a record

`self.resource_ref.message_subscribe(...)` (`portal/wizard/portal_share.py:116`),
`project.collaborator_ids` (`project/wizard/project_share_wizard.py:82`), 19 errors
`Item "None" of "Any | None"`; `menu.action.id` of `ir.ui.menu`
(`mrp/tests/test_order.py:5592`), one more.

A `Reference` that holds nothing reads `None`, and `None.message_subscribe` raises. It
holds nothing also when it was given a value: `Reference.convert_to_cache` keeps
`"model,id"` only if `env[model].browse(id).exists()` and the model is one of the
selection, else `None`. The wizards compute the field from `res_model` and `res_id`
(`'%s,%s' % (wizard.res_model, wizard.res_id or 0)`, `portal_share.py:38`): both are
required, yet the reference is empty when the record was deleted, when `res_id` is `0`,
and when the model is not installed (the method assigns `None` then, line 40). Whether a
wizard is opened for a record that exists is what the data says, not the code:
`ir.ui.menu.action` is empty for every menu that only groups others.

### An override is not callable like the method it overrides

17 errors `Signature of "..." incompatible with supertype`, on 15 lines (one line of
`website/models/ir_actions_server.py` overrides three classes). mypy alone does not
report them: the class of `sale` and the class of `product` are one model only for the
plugin, which gives them Odoo's registry order. Each is a call that the overridden
method takes and the override does not:

- an argument or its default dropped (9 errors): `def _filter_to_unlink(self)` of
  `sale` and `stock` (`sale/models/product_product.py:99`, `stock/models/product.py:673`)
  over `def _filter_to_unlink(self, check_access=True)` of `product`, so
  `products._filter_to_unlink(check_access=False)` raises `TypeError` once `sale` is
  installed; `view_header_get(self, view_id, view_type)` (`account`, `stock`, `product`)
  over `view_id=None, view_type='form'` of `base`; `purchase/models/product.py:131`;
  `_get_eval_context(self, action)` of `website` over `action=None`;
- `**kwargs` dropped (2): `_get_product_catalog_record_lines(self, product_ids,
  child_field=False)` (`account/models/account_move.py:2674`,
  `purchase/models/purchase_order.py:1040`) over `(..., child_field=False, **kwargs)` of
  the mixin, which passes its `**kwargs` on (`product/models/product_catalog_mixin.py:94`):
  an Odoo bug;
- named arguments taken only by keyword (4): `message_post_with_source(self, source_ref,
  **kwargs)` (`mass_mailing/models/mail_thread.py:39`, and `message_mail_with_source` at
  line 31) over `(self, source_ref, render_values=None, message_type='notification',
  ..., **kwargs)` of `mail`;
  `sale/models/sale_order.py:2176`, `website_sale/models/website_snippet_filter.py:19`.
  `thread.message_post_with_source(ref, values)` raises. Odoo's own calls pass them by
  keyword; a rule that accepted such an override would accept the positional call of an
  addon author as well;
- a parameter renamed (1): `_remove_provider(self, code, **kwargs)`
  (`account_payment/models/payment_provider.py:138`) over `(self, provider_code,
  **kwargs)`: `_remove_provider(provider_code="x")` raises;
- a positional-only marker dropped (1): `_to_store(self, store, **kwargs)`
  (`im_livechat/models/mail_message.py:24`) over `(self, store, /, *, fields=None,
  **kwargs)` of `rating`. The base takes `store=` as one of its `**kwargs`, the override
  binds it to its parameter: `_to_store(s, store=...)` raises "multiple values". No code
  writes that call, and the error is still what the two signatures say; to accept it the
  plugin would have to decide which calls nobody writes.

The fix is in the override, not in the checker.

### Odoo's own bugs

The plugin reports them and they stay: `(1, "=", 0)` as a domain leaf
(`hr/models/hr_department.py:50`), `state in 'validate'` and `not in ('cancel')`
(substring tests: `hr_holidays/models/hr_leave.py:1124`,
`stock/wizard/stock_picking_return.py:62`), selection values that the field does not
have (`'done'` of `sale.order.state`, `'asset_bank'` of `account.account.account_type`),
`configs = super().write(vals)` then `configs._check_...()` on the `True` that `write`
returns (`event/models/res_config_settings.py:75`), a field of another addon read
without depending on it (`account/models/account_move.py:6702`), `products = False` that
reaches `len(products)` when the context has neither product key
(`stock/models/product.py:1052-1057`).

## What cannot be derived from Odoo's code

### `account.root`: ids that are strings

`root.id[:-1]` (`account/models/account_root.py:38`). The model is a view over account
codes (`_auto = False`, `_table_query = '0'`) and its `browse` takes the codes as ids. It
declares no `id` field: `_fields["id"]` is the `fields.Id` every model has, and nothing
in the class says the ids are strings. A rule could only name this model, and a rule
that names a model is not derived from Odoo's code.

### `records.grouped(key).get(value)` of a key the plugin does not see the dict has

`groups.get(key)` is the records only where the `for` right after `groups =
records.grouped(...)` goes through the same path of the same records (`checks.md`).
Elsewhere it keeps `None`: a statement between the two, a key from other records
(`for company in self:` over `journals.grouped("company_id")`) or from another
expression (`groups.get(line.order_id)`), a key the code knows by its data (`groups.get
("posted")`). In Odoo 17, 18, 19 and 20, 4 or 5 functions each read such a dict by `get`
in the `for` right after it over the same path; the only other `for` right after a
`grouped` that reads the dict by `get` goes through other records (`l10n_tr_nilvera`,
and `discuss_channel` in Odoo 20), where the key may be missing (an AST scan of the
sources, 2026-11-29). `groups[key]` is the form that type-checks.

### A value whose type depends on another value

The code is right because two values go together, which a type cannot say:

- `attachments` holds `None` for the images not uploaded yet, a loop over every index
  fills them, and the next loop reads them (`mass_mailing/models/mailing.py:1476`): that
  no `None` is left follows from the loop covering every index.
- `qtype = self._type_match.get(question.question_type, (False, False))`, then
  `qtype[1][0]` under `if question.question_type == "matrix":`
  (`survey/tests/common.py:144`): `qtype[1]` is a tuple only for that one key, and the
  default `(False, False)` is never used for it. (The other half of the type, the join
  of the dict's values, is work to do: below.)
- `action.type == "ir.actions.act_window" and action.res_model`
  (`mail/models/ir_ui_menu.py:59`): `menu.action` is a `Reference` to one of the action
  models, and only `ir.actions.act_window` has `res_model`. `type` is a `Char` field
  whose default each action model sets: a value of the data, not a type the union could
  be narrowed by. `isinstance(action, type(self.env["ir.actions.act_window"]))` or
  `action._name == "ir.actions.act_window"` would say it to a reader, and the second
  is to do (narrowing by `_name ==`, listed below).

### `None` for a parameter Odoo annotates `str`

`session.set_opening_control(0, None)` in the tests of `point_of_sale`, `pos_hr` and
`pos_online_payment` (12 calls); Odoo's own code passes `""`
(`pos_self_order/models/pos_config.py:343`):
Odoo declares `def set_opening_control(self, cashbox_value: int, notes: str)`
(`point_of_sale/models/pos_session.py:1779`). The plugin corrects what Odoo leaves
untyped or types wrongly at run time; an annotation Odoo wrote is what the method
promises, and the calls do not keep to it.

### `value or False` leaves `Literal[True]`

`move_directions = self.env.context.get('move_directions') or False`, then `if
move_directions: move_directions.get(...)` (`stock_account/models/stock_move.py:718-723`,
`purchase_stock/models/stock_move.py:226`). The plugin declares such a variable `Any |
Literal[False]` (`rebound_variables`), and with a typed left operand that is enough:
`partner = self.partner_id or False` is `Partner | Literal[False]`. Here the left operand
is `Any` (a context value), and mypy types the right operand of `or` in the context of
the left one alone when that one holds `Any` (`ExpressionChecker._combined_context`,
"Any should be contagious"): the declared type is dropped, the `False` becomes `bool`,
and `if move_directions:` leaves `Literal[True]`.

mypy calls no plugin hook for a boolean operator, and the type context is its own, so a
rule could only rewrite the source before mypy checks it (`False` into a cast to
`Literal[False]`). That changes the code mypy checks, not the types Odoo declares, and
where the left operand is typed the cast is redundant, which mypy reports under
`warn_redundant_casts`. `max(..., default=False)` is a call, and there the plugin keeps
the literal.

### `(x := v)` where `v` may be `False` leaves `Literal[True]`

`if (first := next((t for t in self if t.name), False)): first.name` reports `Item
"bool" of "Thing | Literal[True]"`. mypy types the value of `:=` before the assignment
and with no context (`ExpressionChecker.visit_assignment_expr`), so the `False` is
`bool` whatever the variable is declared, and the test narrows that type. The plugin
counts the walrus as a binding (`rebound_variables`) but not its value, which would
declare the variable `Any | Literal[False]` and keep the `Literal[True]` where branches
meet. Odoo 17-20 have 2 to 7 such walruses each (`.get(k, False)` of a dict or context
most of them, `sale_project/models/sale_order_line.py` with `next(..., False)`).

## Errors not reported

### A field redefined across an import cycle, over one an earlier class declares

`theme_id = fields.Char()` in one class of a model, `theme_id = fields.Many2one(...)` in
a later class of it in another module of the same addon: the second is an incompatible
override, and it is reported or not by the order mypy checks the two modules in, when
they form an import cycle (`_inherits` and the addon's modules make one). mypy does the
same without the plugin: with `class A: theme = make()` (`make() -> str`) in `a.py`,
`class B(a.A): theme = 1` in `b.py` and `a.py` importing `b`, `mypy b.py a.py` reports
the `int` over `str` and `mypy a.py b.py` reports nothing (mypy 2.1.0 and 2.4.1,
`-m b -m a` and `-m a -m b` alike); without the cycle both orders report it. The type of
a class attribute inferred from its value is known only once its module is checked, and
mypy checks the overriding class against a base whose type is not known yet as
compatible.

The plugin takes the types of fields from mypy's own inference of `fields.X(...)`; to
know them before the check it would have to type every field at semantic analysis,
itself, which is a second implementation of what mypy infers for each field, for one
error mypy misses in Python too. A check of its own that compares the field classes of
the two definitions (the scan has them) is not that: it would see `Char` over
`Many2one`, but not a `Many2one` to another comodel or a `Selection` with other keys,
which mypy's check of the override compares; and in the order mypy reports, the line
would have two errors for one cause. Taking mypy's check away for fields
(`allow_incompatible_override`) to leave only the plugin's would lose those other
cases in both orders.

### A field written between the filter (or search) and the read keeps the proof

`todo = self.filtered(lambda a: a.res_model)`, then `todo.write({"res_model": False})`
or `for a in todo: a.res_model = False`, then `todo.grouped("res_model")`: the plugin
types the keys `str`, and at run time one is `False`. The same holds for a search whose
domain set the field and for `filtered("res_model")`.

- After a direct assignment (`todo.res_model = False`) mypy reads the field as `Any`,
  with or without the proof: Odoo leaves the value parameter of `Field.__set__` without
  annotation, and mypy narrows the attribute to the type the setter takes (`Any`). So
  the proof changes no read after such a write; it keeps `str` after a write through
  `write()` / `update()`, through another name of the records or in a loop over them,
  and in every `mapped()` / `grouped()` call (mypy narrows no call).
- Dropping the proof wherever the function writes the field would bring back the false
  positives the rule removes: a compute method reads the field it is about to assign
  (`for rec in self.filtered("code"): rec.code = rec.code.strip()`), and so do most
  `onchange` methods. Telling the reads before the write from those after it, through
  loops, `write()` calls with computed dicts and aliases of the records, is a flow
  analysis of the function that the plugin does not have (mypy gives hooks no flow
  facts of attribute writes on records).

### A required field read off records a search may not have found

`first_company = self.env["res.company"].search([], limit=1)`, then
`first_company.name[:5]` (`stock/models/res_company.py:126`, Odoo 18): with
`required_values` on, `name` reads `str`, and of no records Odoo reads `False`. The
proof of a search's domain or of `filtered(...)` is not trusted there without a test
that records are there; `required_values` is not tied to the records it is read off.

- Tying it to them (the same test, for locals bound to a search or `filtered`) was
  measured on the big benchmark (Odoo 18, 36 addons): 3 more errors, each safe through
  data the function does not see: a database always has a company (the line above), a
  test reads the move its own setup posted (`account/tests/test_account_move_date_algorithm.py:294`)
  and the scheduler its event created (`event/tests/test_event_flow.py:60`). None is a
  bug the plugin could show.
- `required_values` is the setting that reads saved records as code that reads them
  sees them (see [configuration](configuration.md#options)); `required_values = false`
  reads every such field as Odoo declares it, empty records included.

### A list filled where the plugin does not look keeps the proof of what it was bound to

`ids = found.ids`, then `self._remember(ids)` (a helper that appends to its argument),
then `if ids: found.name`: the test proves `found` has records, and at run time `ids`
may hold only what the helper added. A local bound to a filled one keeps its proof
(`upd = found`, `found.update(...)`: the same object), and so does one filled only by its
own `x += v` after its test. A local the function itself fills proves nothing
(`ids.append(0)`, `ids.update(...)`, `ids[k] = v`, `ids |= {...}` in a nested function
or a method of a class in it), nor one a local that may hold the same object fills
(`rows = ids`, `rows = c and ids`, `rows = [] or ids`, `rows = ids if c else []`, `rows,
n = ids, 0`, `(rows := ids)`, `rows = ids = ...`, in a nested function too; then
`rows.append(0)` or `rows += [0]`), nor one bound to `c and ...` where `c` may hold a
filled object (`ids = c and found.ids`, then `c.append(0)`, or `c = d` and
`d.append(0)`: `ids` may be that list, true while `found.ids` was never read). These are
not followed:

- A call the list is passed to. Whether a callee changes its argument is in the
  callee's body, often in another module or addon, and an override may change it; the
  rewrite of the tests runs before mypy checks the module, without types. Following
  calls is an analysis across functions that the plugin does not do. Taking every call
  that is given the list as a fill would drop the proof of about one in five such
  locals, and Odoo passes them on to calls that do not fill them (`browse(ids)`,
  `search([("id", "in", ids)])`, `Command.set(ids)`, `set(ids)`). In Odoo 17, 18, 19 and
  20, 52, 60, 67 and 77 locals bound to `x.ids`, `x or []` / `{}` or `a and b` are
  tested and then the records are read; 12, 11, 14 and 17 of them are given to a call
  somewhere in the function, one before the test (`messages_to_check = self.ids`,
  `mail/models/mail_message.py:553`, Odoo 17), and that one is bound again to a
  `set(...)` first (an ast scan of the sources, 2026-11-22).
- A holder of the list: an attribute, an item or a display (`self.rows = ids`, then
  `self.rows.append(0)`; `holder = [ids]`, then `holder[0].append(0)`), or a tuple bound
  whole and unpacked later (`pair = ids, 0`, then `rows, n = pair`). Which attribute or
  item holds which list is known only at run time, and an attribute may be filled in
  another method: that is an analysis of objects across the heap. Of the tested locals
  above, the code reads 3, 5, 4 and 4 at all between the binding and the test (a field
  of a record, a loop over it, a test, a bool stored in a dict, the `set(...)` above),
  and none of those reads puts the list in a holder.
- Names that hold one object from outside the function: two parameters given the same
  list (`def f(self, a, b)` called as `f(ids, ids)`), or two reads of one attribute (`a =
  self.cache`, `b = self.cache`). Which names share the object is decided by the caller
  or by the heap, at run time, as for the holders above; within the function the two
  names have no binding to each other.
- A container emptied and then filled again. `y = c or []` holds `c` only when `c` is
  true then, so filling `y` cannot make `c` true; but `c.clear()`, then `n = y and
  found.ids`, then `c.append(0)` makes `n` (that same list) true while `found.ids` was
  never read. Following it means ordering the emptying and the fills, and the scan
  takes a fill anywhere in the function without an order. In Odoo 17, 18, 19 and 20 no
  function has it: of 35931, 43349, 47787 and 53936 functions, with 366, 446, 473 and
  530 locals bound to `c or ...` with `c` a local, none empties `c` (`clear`, `pop`,
  `remove`, `popitem`, `discard`, `popleft`, `del c[...]`) while the local bound to it
  is an operand of `and` before the last (an ast scan, 2026-11-22).
- Fills that only some containers make (`Counter.subtract(...)` is counted, as it adds
  the keys it is given): `c -= other`, as a `Counter` keeps a count that `other` takes
  below zero as one above it, and a read of a `defaultdict` item, `d[k]`, which adds the
  key. On numbers and sets `-=` binds the name again or takes items away, and an item
  read is how a list is read; the scan runs without types, so taking them as fills
  would drop the proof of every local counted down through another name and of every
  one read by item. In Odoo 17, 18, 19 and 20,
  no tested local of those forms is counted down with `-=`, and 35, 44, 50 and 49 of the
  308, 358, 422 and 470 are read by item (an ast scan, 2026-11-22).

### A field of the comodel, or a comparison, does not prove the records a search found

`found = self.search(...)`, then `if found.partner_id.name:` or `if found.state ==
"done":`, then `found.name`: the read keeps `False`, although a true
`found.partner_id.name` or `found.state == "done"` proves there are records. A true
read of a field of the records themselves does prove them (`if found.partner_id:`):
off no records Odoo reads the null value of a field, false. A read off a field read
proves the first one only when its name is a field of the comodel (`env` or a method
is true of no records too), and `odoo_typing.proven.proven` is given the fields of the
records' own model only, not those of their comodels; a comparison with a true value is
a fact the tests do not give for any expression yet (`self.assertEqual(x, "done")`
neither). The rule that
these reads keep `False` until such a test added no error to the benchmarks (Odoo 17,
18, 19 and 20), so neither form has a site there.

### An empty field in an assertion that does not fail the test

A field an assertion of a test uses reads as set where an empty one raises, since the
test then fails (`docs/checks.md`). These shapes are not reported though nothing fails:

- two fields that may both be empty under an ordering or arithmetic operator:
  `self.assertTrue(leave.date_from <= leave.date_to)`, `self.assertFalse(a.day -
  b.day)`. One empty and one set raise (`False <= date`), which is what mypy reports
  there; of two empty ones `False <= False` is true and `False - False` is `0`, a pair
  mypy reports nowhere;
- one field under an operator `bool` has too, whose value goes on to another call:
  `self.assertEqual(label(x.name * 2), "xx")`, where `False * 2` is `0`;
- an assertion whose exception the test expects: `with self.assertRaises(TypeError):
  self.assertIn("x", order.name)`, one under `try: ... except Exception:`, or one in a
  function the test gives to `self.assertRaises(TypeError, check)`. The rule does not
  look at what is around the assertion (a context manager whose `__exit__` may return
  `True`, as mypy reads it, a `try` with handlers, or what calls a nested function: it
  is checked as a function of its own).

None of them is in the benchmarked addons of Odoo 18; the test of the rule pins each one.

### Records that `isinstance` narrows to two models are not checked as records of either

`isinstance(note, self.env.registry["t.mixin"])` with records of a model that does not
inherit `t.mixin` makes them mypy's intersection of the two classes
(`<subclass of "Note" and "Mixin">`): fields and methods of both read as declared, but
`write`, `create`, domains and field paths of them are not checked, as for records of
no known model. Their model is one that inherits both, whose fields the plugin would
have to join from the two. In the benchmarked addons of Odoo 18 no such branch writes
or searches the narrowed records; the test of the rule pins the case.

### A field read off a class named in the code is typed from the merged definitions

`Partner.name` (the class by its name, as `import`ed) is the field object, and its
attributes come from the definitions of the field as the reading addon sees them, as for
`type(partner).name` or `self.pool["res.partner"].name`. At run time the field object of a
definition class holds only what that class passes: in Odoo 18 a field of a class that is
neither the model's registry class nor a direct `fields.X(...)` of it is not set up
(`odoo/fields.py:392-404`), so a `related` field there has `related = None`, and a literal
that only another addon's definition passes is not on it. So `if Mixin.named.related is
None:` is taken as never true. A field that only another addon's class defines reads too
(the class has the merged MRO, as for records), where Python raises `AttributeError`. In
Odoo 17-20 no code reads a field off a definition class by its name this way (an AST scan
of the sources, 2026-11-29).

### The other side of a model guard on its own line

`env["sale.order"] if "sale.order" in self.env else self.env.ref("sale.x")`, or
`"sale.order" in self.env and a or self.env.ref("sale.y")`, all on one line, in an addon
that does not depend on `sale`: the line is taken to run with `sale` (the one addon that
defines `sale.order`), and the XML id, the models and the vals keys of `sale`'s closure
in the `else` branch or after `or` are not reported, although that part runs exactly
when `sale` is not there. A guard covers lines, not columns: the true branch of a
conditional expression and the operands of `and` after the test are its lines, and the
other parts of the expression may share them. A guard by columns would need every check
that asks for it (models, XML ids, vals keys, fields) to pass the column of what it
reports. In Odoo 17, 18, 19 and 20 the only expression whose other side shares a line
with a model test of `env` is one in `cloud_storage_migration/models/ir_attachment.py`
(Odoo 18, 19 and 20), of `documents.document`, a model no addon on the path defines
(an ast scan of the sources, 2026-11-25).

### A file whose only mention of a model is its guard is not checked again when another addon comes to define it

`if "sale.order" in self.env: partner.write({"sale_warn": ...})` in a file that never
reads `env["sale.order"]`: whether the line runs with `sale` depends on how many addons
on the path define `sale.order`. The incremental cache rechecks a file when an addon
that defines a model the file names is added or removed (`fingerprint.py`,
`_outside_definers`), and the models it names are those of `env[...]`, comodels and
`env.<attr>`, not those of `"m" in env`. So after a second addon that defines
`sale.order` is added to the path, or `sale` is removed, mypy keeps the result of the
earlier run. The same holds for `self.ensure_installed("sale")`, whose closure the cache
does not record. Recording the models of a file's guards is a change of the cache key
that needs a check of its own; Odoo's own addons are not affected, as the cache does
not take this digest for their files.

### `env.ref("__export__.x", raise_if_not_found=False)` counts as an addon the path does not have

A guard of an XML id names its addon; `__export__` and `__import__` are not addons but
the modules Odoo gives the ids it makes for exported and imported records. Under such a
guard the line is taken to run with an addon the path does not have, which may add any
field and extend any model: fields are not reported and models are `Any` there, as
under a guard of an Odoo Enterprise addon (`account_iso20022`,
`point_of_sale/models/account_payment.py:32`, Odoo 18). In Odoo 17, 18, 19 and 20 no
code guards an id of those modules (a grep of the sources, 2026-11-25).

### A field object rebound by `:=` keeps the field of its `=`

`field = records._fields["code"]`, then `if (field := records._fields["name"]):
field.size`: the attributes of `field` come from the definitions of `code`, the field of
the one `=` that binds it (`hooks/field_objects.py`, `function_bindings`), not from those
of `name`. Where `code` passes `size=5` and `name` passes none, `field.size` is `int`, and
a use of it as `int` is not reported although it may be `None`. Taking a local the walrus
rebinds as unresolved would give the declared type, which for Odoo 18's bare `compute =
None` makes `if field.compute:` never true. In Odoo 17, 18, 19 and 20 no local bound to a
field object is rebound by a walrus (an AST scan of the sources, 2026-11-29).

### A variable a part of an expression binds with `:=` is `Any` after that expression

`[p for thing in self if (p := thing.partner_id)]`, `if a and (partner := ...)` or
`(x := v) if c else w`, in a function that binds the variable again: the walrus gives
the variable its value's type only in the body of the `if` or `while` whose test
narrows it. Right after the expression, and in a branch the test does not narrow, the
variable is as declared, `Any` (or `Any | Literal[False]`, where an attribute read is
`union-attr` on `bool`), so a field or attribute misread there is not reported; after
the `if` it is as where branches meet. mypy checks a comprehension, an operand of
`and`/`or` after the first and the arms of a conditional expression in a frame that may
not run (`binder.frame_context(can_skip=True, fall_through=0)`) and drops what it binds
there, as after an `if` with no `else` that binds it with `=`; the `if` and `while` that
test the expression narrow by its type map.
A variable that a function binds only by that walrus is not declared and keeps the
type mypy infers. In Odoo 17, 18, 19 and 20 no read of such a variable loses an error:
it is bound again before the read, read where the test narrows it, read where its type
is not checked (a dict value), or every branch that reaches the read gives one type (an
AST scan of the sources and of the owner's projects, 2026-11-29).

### `(x := 0)` then `x += v`, and a `:=` in a nested function's default

`x += v` counts as a binding after `x = 0` (a number of another type may follow), not
after `(x := 0)`: the plugin takes the walrus as a binding with no value, as mypy types
that value with no context. So `while (total := 0) < limit: total += line.balance` is
the `assignment` error mypy reports for `float` into `int`. A walrus in the default of
a function defined in another (`def inner(x=(y := v)):`) binds a variable of the
outer one, but neither function counts it. Odoo 17, 18, 19 and 20 have neither (an AST
scan of the sources, 2026-11-29).

## Not gone through yet

Groups of errors that only the plugin reports and that have no entry above and no rule
yet. They are work to do:

- a field read under `isinstance(self.env[self._name],
  self.env.registry["mail.activity.mixin"])` (`mail/models/mail_thread.py:4783`): mypy
  narrows names and attributes, not `self.env[self._name]`, and the records read after
  it are another variable (`thread`), so it is narrowing of `self` that would carry
  over;
- tuples and lists that grow by a value of another shape (`domain += (...)`:
  `mrp/models/stock_rule.py:148`, `stock/models/stock_move.py:1370`);
- the errors of the empty-field group that sit under a guard Odoo wrote and that a rule
  could follow: the group is not broken down line by line yet;
- a variable bound from a conditional expression, narrowed by its condition:
  `to_confirm = self.filtered(...) if confirming else None`, then `if confirming:
  to_confirm._update_mail_schedulers()` (`event/models/event_registration.py:236` on
  Odoo 18, `:290` on Odoo 19). The rule for a condition kept in a variable (`docs/checks.md`) covers the
  other direction (`value = x if cond else False`, then `if value:`); this one is the
  same proof read from the condition;
- a class attribute bound once from a dict display of values of different types
  (`_type_match` of `survey/tests/common.py`, read at lines 62, 67, 78, 80): the rule
  for such a display covers local variables only;
- narrowing by `records._name == "model"` (`mail/models/mail_render_mixin.py:357`,
  `website/models/theme_models.py:79`): mypy calls no hook where a branch begins, so a
  rule needs the source scan of the branches, as for the reads above;
- attributes a mixin's methods read that every model using the mixin declares
  (`self._track_duration_field` of `mail.tracking.duration.mixin`, 8 errors;
  `self.message_post_with_source` of `mail.activity.mixin`): mypy reports them without
  the plugin too. A rule needs the models that inherit the mixin on the whole addons
  path, and the mixin's module checked again when one of them changes;
- `self.f` read directly under a test kept in a variable (`field = self._fields.get("f")`,
  `if field:`, `self.f`): the records taken from `self` there have the field
  (`self.sudo().f`), `self` itself does not, because mypy calls no hook where the
  variable is tested. No such read in the 36 addons; to do when one is found;
- the views of records asked with `"f" in records` (not kept in a variable) bound to a
  variable inside the block and read after it: `first = self.browse()`, `if "f" in
  self._fields: first = self.sudo()`, then `first.f` is not reported. mypy keeps the
  type with the field when it joins the branches (the field does not change the class,
  and the union keeps the first item), as it does for its own `hasattr`. The views
  given the field by a test kept in a variable (`field = self._fields.get("f")`) are
  checked against this; those of the `in` question are not yet;
- a field an assertion of a test uses, in the places the rule for assertions leaves
  (`docs/checks.md`): the left operand of `in` over a string (`self.assertTrue(partner.name
  in mail.body)`; with a field on each side the report names the left one once the right
  reads as set), an argument of a call that surely raises on `False` (`len(x.name)`,
  `literal_eval(mailing.mailing_domain)`: 9 lines of
  `mass_mailing/tests/test_mailing_internals.py` on Odoo 18), a lambda or a generator
  that `filtered`, `sorted` or `all` run at once (`all(order.access_token in
  mail.body_html for order in orders)`,
  `website_sale/tests/test_website_sale_cart_recovery.py:124`), the argument of an
  ordering assertion (`assertLess(a.date, b.date)`, overloaded in typeshed, while
  `assertTrue(a.date < b.date)` is covered) or of an assertion Odoo defines
  (`assertXMLEqual`), `display_name` on Odoo 17-18 with `required_values = false`, and a
  local bound to the field before the assertion (`deadline = move.date_deadline`, then
  `self.assertEqual(x, deadline + timedelta(days=1))`:
  `purchase_stock/tests/test_old_rules.py:294`);
- reads of a field where a test says it is missing that are not reported. mypy gives
  the records the field in both branches of `if "f" in records:` (it narrows the operand
  of `in` to the recorded type either way and calls no hook where a branch begins), so
  the plugin finds the reads in the source, and reports only the plain ones. Left:
  - inside one expression (`"f" in records or records.f`, `records.f if "f" not in
    records else None`): the parts may share a line with the test; to do with columns;
  - through another name or a view (`r = records`, then `r.f`; `records.sudo().f`): the
    scan matches the records as written;
  - after an `elif` branch that returns, and after a branch whose last statement is an
    `if` that returns on every path: the scan follows one `if` and its literal last
    statement;
  - after a branch that ends with a `skipTest` the plugin does not know to raise: of a
    receiver typed `Any` (a parameter without annotation), of one it does not look up
    (an attribute such as `self.case`) or of another kind (`super()`), or on a line
    another statement of the branch shares (`x = 1; self.skipTest()`), since mypy's
    calls are found by their line;
  - where the statements bind the name again (also by a walrus in a comprehension, by
    `nonlocal` or `global` in a nested function, by assigning to `self.partner` when
    the records are `self.partner`) or ask again (`hasattr`, `isinstance`, another
    `in`): nothing is reported there at all, since the name may hold other records.

### `name_create` keeps `False` through `super()`, an override, or another `_rec_name`

Odoo 18-19 declare `name_create` as `tuple[int, str] | Literal[False]`, and the plugin
drops `False` only for a call of `BaseModel`'s own method on a model with a `name`
field. The call keeps `False`:

- when `_rec_name` names another field and the model has no `name` field
  (`test_base_automation/models/test_base_automation.py:193` on 18, `:202` on 19,
  `_rec_name = "description"`), although Odoo asserts that `_rec_name` is a field when
  it sets the model up and then creates the record: the registry keeps a model's
  fields, not its `_rec_name`;
- through `super().name_create(...)` in an override: mypy asks no method hook for a
  call of `super()`, only the function hook `"name_create of BaseModel"`. On the
  big benchmark (Odoo 18) `mrp/models/mrp_bom.py:308` (`_rec_name =
  "product_tmpl_id"`, `result[0]` of the `super()` call) stays reported;
- on a model that overrides `name_create`, also one that only returns its `super()`
  call (the override's result is what the method it overrides declares): an override
  may return `False` (Odoo's `stock.quant` does).

The other way round, the call loses `False` when an addon outside the calling addon's
dependencies overrides `name_create` on a model with a `name` field and returns `False`
there: the plugin sees the method as the calling addon's view resolves it. In Odoo
17-20 the only override that returns `False` is `stock.quant`'s, a model with no `name`
field.
