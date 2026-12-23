from collections import defaultdict
from datetime import timedelta

from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero
from odoo.tools.sql import drop_constraint


class PurchaseStockRevaluation(models.Model):
    _name = "purchase.stock.revaluation"
    _description = "Purchase Stock Revaluation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    def _auto_init(self):
        result = super()._auto_init()
        # Version 18.0.2 enforced one record per bill.  Cancellation keeps
        # history, so remove that legacy constraint before module tests and
        # replace it with the state-aware Python constraint below.
        self._cr.execute(
            """
                SELECT conname
                  FROM pg_constraint
                 WHERE conrelid = %s::regclass
                   AND contype = 'u'
                   AND pg_get_constraintdef(oid) = 'UNIQUE (bill_id)'
            """,
            [self._table],
        )
        for constraint_name, in self._cr.fetchall():
            drop_constraint(self._cr, self._table, constraint_name)
        return result

    name = fields.Char(default="New", copy=False, readonly=True, tracking=True)
    mode = fields.Selection(
        [("manual", "Manual"), ("auto", "Auto from Bill")],
        required=True,
        default="manual",
        copy=False,
        tracking=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("validated", "Validated"),
            ("cancel", "Cancelled"),
        ],
        required=True,
        default="draft",
        copy=False,
        tracking=True,
        index=True,
    )
    bill_id = fields.Many2one(
        "account.move",
        string="Vendor Bill",
        required=True,
        copy=False,
        index=True,
        check_company=True,
        domain="[('move_type', '=', 'in_invoice'), ('state', '=', 'posted')]",
        tracking=True,
    )
    packing_list_ids = fields.Many2many(
        "packing.lists",
        "purchase_stock_revaluation_packing_list_rel",
        "revaluation_id",
        "packing_list_id",
        string="Packing Lists",
        copy=False,
        readonly=True,
    )
    picking_ids = fields.Many2many(
        "stock.picking",
        "purchase_stock_revaluation_picking_rel",
        "revaluation_id",
        "picking_id",
        string="GRN / RGRN",
        copy=False,
        domain="[('state', '=', 'done'), ('company_id', '=', company_id)]",
        tracking=True,
    )
    date = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company, index=True,
    )
    currency_id = fields.Many2one(
        "res.currency", related="company_id.currency_id", readonly=True,
    )
    line_ids = fields.One2many(
        "purchase.stock.revaluation.line",
        "revaluation_id",
        string="Revaluation Lines",
        copy=False,
    )
    adjustment_reason = fields.Text(copy=False, tracking=True)
    entry_id = fields.Many2one(
        "account.move",
        string="Revaluation Journal Entry",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
        tracking=True,
    )
    reversal_entry_id = fields.Many2one(
        "account.move",
        string="Reversal Journal Entry",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
        tracking=True,
    )
    cancellation_date = fields.Date(copy=False, readonly=True, tracking=True)
    entry_count = fields.Integer(compute="_compute_entry_count")

    @api.depends("entry_id", "reversal_entry_id")
    def _compute_entry_count(self):
        for record in self:
            record.entry_count = len(record.entry_id | record.reversal_entry_id)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "purchase.stock.revaluation"
                ) or "New"
            bill = self.env["account.move"].browse(vals.get("bill_id")).exists()
            if bill:
                vals.setdefault("company_id", bill.company_id.id)
                vals.setdefault("date", bill.date)
        return super().create(vals_list)

    @api.constrains("bill_id", "state")
    def _check_one_active_revaluation_per_bill(self):
        for record in self.filtered(lambda item: item.state != "cancel"):
            if self.search_count([
                ("bill_id", "=", record.bill_id.id),
                ("state", "!=", "cancel"),
                ("id", "!=", record.id),
            ]):
                raise ValidationError(
                    _("An active purchase stock revaluation already exists for this vendor bill.")
                )

    def write(self, vals):
        protected = {"bill_id", "picking_ids", "date", "line_ids", "mode"}
        if protected.intersection(vals) and any(record.state != "draft" for record in self):
            raise UserError(_("Only draft revaluations can be edited."))
        return super().write(vals)

    def unlink(self):
        if any(record.state == "validated" for record in self):
            raise UserError(_("Validated revaluations cannot be deleted."))
        return super().unlink()

    @api.onchange("bill_id")
    def _onchange_bill_id(self):
        if self.bill_id:
            self.company_id = self.bill_id.company_id
            self.date = self.bill_id.date
            packing = self.bill_id.packing_lists_id
            self.packing_list_ids = packing
            self.picking_ids = self._get_bill_related_pickings()
            self.line_ids = [Command.clear()]

    def _get_bill_related_pickings(self):
        self.ensure_one()
        packing = self.bill_id.packing_lists_id
        if not packing:
            return self.env["stock.picking"]
        pickings = packing.picking_ids.filtered(lambda picking: picking.state == "done")
        moves = pickings.move_ids
        moves_to_scan = moves
        while moves_to_scan:
            returned_moves = moves_to_scan.returned_move_ids.filtered(
                lambda move: move.state == "done"
            ) - moves
            if not returned_moves:
                break
            moves |= returned_moves
            moves_to_scan = returned_moves
        return (pickings | moves.picking_id).filtered(lambda picking: picking.state == "done")

    def action_recompute(self):
        for record in self:
            if record.state != "draft":
                raise UserError(_("Only draft revaluations can be recomputed."))
            if record.bill_id.state != "posted":
                raise UserError(_("The vendor bill must be posted first."))
            packing = record.bill_id.packing_lists_id
            if packing:
                record.packing_list_ids = packing
            if record.mode == "auto" or not record.picking_ids:
                record.picking_ids = record._get_bill_related_pickings()
            line_commands = record._prepare_revaluation_line_commands()
            record.line_ids = [Command.clear(), *line_commands]
        return True

    def _prepare_revaluation_line_commands(self):
        self.ensure_one()
        bill_data = self._get_bill_data_by_product()
        if not bill_data or not self.picking_ids:
            return []
        grn_data = self._get_grn_data_by_product(set(bill_data))
        product_ids = set(bill_data).intersection(grn_data)
        location_data = (
            self._get_location_data_by_product({
                product_id: grn_data[product_id]["location_ids"]
                for product_id in product_ids
            })
            if self.mode == "auto"
            else {}
        )
        commands = []
        for product_id in sorted(product_ids):
            product = self.env["product.product"].browse(product_id)
            bill_values = bill_data[product_id]
            grn_values = grn_data[product_id]
            difference = self.currency_id.round(
                bill_values["total"] - grn_values["total"]
            )
            if self.currency_id.is_zero(difference):
                continue
            common_vals = {
                "product_id": product_id,
                "bill_qty": bill_values["qty"],
                "bill_price": bill_values["total"] / bill_values["qty"]
                if bill_values["qty"] else 0.0,
                "bill_total_amount": bill_values["total"],
                "grn_total_qty": grn_values["qty"],
                "grn_cost": grn_values["total"] / grn_values["qty"]
                if grn_values["qty"] else 0.0,
                "grn_total_cost": grn_values["total"],
                "difference": difference,
            }
            if self.mode == "manual":
                commands.append(Command.create(common_vals))
                continue
            locations = location_data.get(product_id, {})
            for location_id in sorted(locations):
                quantities = locations[location_id]
                if float_is_zero(
                    quantities["closing"], precision_rounding=product.uom_id.rounding
                ) and float_is_zero(
                    quantities["cogs"], precision_rounding=product.uom_id.rounding
                ):
                    continue
                commands.append(Command.create({
                    **common_vals,
                    "location_id": location_id,
                    "system_cogs_qty": quantities["cogs"],
                    "cogs_qty": quantities["cogs"],
                    "closing_qty": quantities["closing"],
                }))
        return commands

    def _get_bill_data_by_product(self):
        self.ensure_one()
        result = defaultdict(lambda: {"qty": 0.0, "total": 0.0})
        lines = self.bill_id.invoice_line_ids.filtered(
            lambda line: line._uses_location_purchase_price_revaluation()
        )
        for line in lines:
            product = line.product_id
            quantity = line.product_uom_id._compute_quantity(
                abs(line.quantity), product.uom_id, rounding_method="HALF-UP"
            )
            # Use Odoo's finalized untaxed invoice-line amount so discounts,
            # price-included taxes, and currency rounding are respected.
            amount = abs(line.price_subtotal)
            amount = self.bill_id.currency_id._convert(
                amount, self.currency_id, self.company_id, self.date
            )
            result[product.id]["qty"] += quantity
            result[product.id]["total"] += amount
        return result

    def _get_grn_data_by_product(self, bill_product_ids):
        self.ensure_one()
        result = defaultdict(
            lambda: {"qty": 0.0, "total": 0.0, "location_ids": set()}
        )
        moves = self.picking_ids.move_ids.filtered(
            lambda move: move.state == "done" and move.product_id.id in bill_product_ids
        )
        for move in moves:
            source_usage = move.location_id.usage
            destination_usage = move.location_dest_id.usage
            if source_usage == "supplier" and destination_usage in ("internal", "transit"):
                sign = 1.0
                location = move.location_dest_id
            elif source_usage in ("internal", "transit") and destination_usage == "supplier":
                sign = -1.0
                location = move.location_id
            else:
                continue
            product = move.product_id
            quantity = move.product_uom._compute_quantity(
                move.quantity, product.uom_id, rounding_method="HALF-UP"
            )
            valued_layers = move.stock_valuation_layer_ids.filtered(
                lambda layer: not float_is_zero(
                    layer.quantity, precision_rounding=product.uom_id.rounding
                )
            )
            result[product.id]["qty"] += sign * quantity
            result[product.id]["total"] += sum(valued_layers.mapped("value"))
            result[product.id]["location_ids"].add(location.id)
        return result

    def _get_location_data_by_product(self, product_location_ids):
        self.ensure_one()
        if not product_location_ids:
            return {}
        location_ids = set().union(*product_location_ids.values())
        if not location_ids:
            return {}
        cutoff = fields.Datetime.to_datetime(self.date) + timedelta(days=1)
        move_lines = self.env["stock.move.line"].sudo().search_fetch([
            ("state", "=", "done"),
            ("product_id", "in", list(product_location_ids)),
            ("date", "<", cutoff),
            ("company_id", "=", self.company_id.id),
            "|",
            ("location_id", "in", list(location_ids)),
            ("location_dest_id", "in", list(location_ids)),
        ], [
            "product_id",
            "product_uom_id",
            "quantity",
            "location_id",
            "location_dest_id",
        ])
        result = defaultdict(lambda: defaultdict(lambda: {"closing": 0.0, "cogs": 0.0}))
        for move_line in move_lines:
            product = move_line.product_id
            quantity = move_line.product_uom_id._compute_quantity(
                move_line.quantity, product.uom_id, rounding_method="HALF-UP"
            )
            source = move_line.location_id
            destination = move_line.location_dest_id
            selected_locations = product_location_ids[product.id]
            source_owned = (
                source.id in selected_locations
                and source.usage in ("internal", "transit")
                and (not source.company_id or source.company_id == self.company_id)
            )
            destination_owned = (
                destination.id in selected_locations
                and destination.usage in ("internal", "transit")
                and (
                    not destination.company_id
                    or destination.company_id == self.company_id
                )
            )
            if source_owned:
                result[product.id][source.id]["closing"] -= quantity
            if destination_owned:
                result[product.id][destination.id]["closing"] += quantity
            if source_owned and destination.usage == "customer":
                result[product.id][source.id]["cogs"] += quantity
            elif source.usage == "customer" and destination_owned:
                result[product.id][destination.id]["cogs"] -= quantity
        return result

    def action_submit(self):
        for record in self:
            if record.state != "draft":
                raise UserError(_("Only draft revaluations can be submitted."))
            record._check_ready_for_validation()
            record.with_context(skip_revaluation_lock=True).state = "submitted"
        return True

    def action_draft(self):
        for record in self:
            if record.state != "submitted":
                raise UserError(_("Only submitted revaluations can return to draft."))
            record.with_context(skip_revaluation_lock=True).state = "draft"
        return True

    def action_validate(self):
        for record in self:
            if record.state != "submitted":
                raise UserError(_("The revaluation must be submitted first."))
            if record.entry_id:
                raise UserError(_("This revaluation already has a journal entry."))
            record._check_ready_for_validation()
            entry = record._create_and_post_entry()
            record.with_context(skip_revaluation_lock=True).write({
                "entry_id": entry.id,
                "state": "validated",
            })
            record.bill_id.sudo().write({
                "purchase_price_revaluation_move_id": entry.id,
            })
        return True

    def action_cancel(self):
        self._cancel_revaluation(fields.Date.context_today(self))
        return True

    def _cancel_revaluation(self, cancellation_date, clear_bill_link=False):
        """Cancel documents without deleting their accounting audit trail."""
        cancellation_date = fields.Date.to_date(cancellation_date)
        for record in self:
            if record.state == "cancel":
                if clear_bill_link and record.bill_id.purchase_stock_revaluation_id == record:
                    record.bill_id.sudo().purchase_stock_revaluation_id = False
                continue

            reversal_entry = self.env["account.move"]
            if record.entry_id:
                if record.entry_id.state != "posted":
                    raise UserError(_("The revaluation journal entry must be posted before reversal."))
                reversal_entry = record._create_reversal_entry(cancellation_date)

            record.with_context(skip_revaluation_lock=True).write({
                "state": "cancel",
                "cancellation_date": cancellation_date,
                "reversal_entry_id": reversal_entry.id,
            })
            if clear_bill_link and record.bill_id.purchase_stock_revaluation_id == record:
                record.bill_id.sudo().purchase_stock_revaluation_id = False
        return True

    def _create_reversal_entry(self, reversal_date):
        self.ensure_one()
        if self.reversal_entry_id:
            return self.reversal_entry_id

        reversal_entry = self.entry_id.sudo()._reverse_moves([{
            "date": reversal_date,
            "ref": _("Reversal of purchase stock revaluation: %s") % self.name,
        }], cancel=False)

        original_layers = self.entry_id.stock_valuation_layer_ids.filtered(
            lambda layer: layer.purchase_stock_revaluation_line_id
        )
        reversal_layers = self.env["stock.valuation.layer"]
        if original_layers:
            reversal_layers = self.env["stock.valuation.layer"].sudo().create([
                {
                    "company_id": layer.company_id.id,
                    "product_id": layer.product_id.id,
                    "description": _("Reversal of purchase stock revaluation %s") % self.name,
                    "quantity": 0.0,
                    "unit_cost": 0.0,
                    "value": -layer.value,
                    "remaining_qty": 0.0,
                    "account_move_id": reversal_entry.id,
                    "purchase_price_revaluation_bill_id": self.bill_id.id,
                    "purchase_stock_revaluation_line_id": layer.purchase_stock_revaluation_line_id.id,
                    "purchase_price_revaluation_location_id": layer.purchase_price_revaluation_location_id.id,
                }
                for layer in original_layers
            ])
        reversal_entry._post()

        product_values = defaultdict(float)
        for layer in reversal_layers:
            product_values[layer.product_id] += layer.value
        self._update_revalued_product_costs(product_values)
        return reversal_entry

    def _check_ready_for_validation(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_("There are no revaluation lines."))
        if self.bill_id.state != "posted":
            raise UserError(_("The vendor bill must remain posted."))
        adjusted = self.line_ids.filtered(
            lambda line: self.mode == "auto"
            and float_compare(
                line.cogs_qty,
                line.system_cogs_qty,
                precision_rounding=line.product_uom_id.rounding,
            ) != 0
        )
        if adjusted and not self.adjustment_reason:
            raise ValidationError(_("An adjustment reason is required when COGS quantity is changed."))
        for line in self.line_ids:
            if float_compare(
                line.cogs_qty, 0.0, precision_rounding=line.product_uom_id.rounding
            ) < 0:
                raise ValidationError(_("COGS quantity cannot be negative."))
            if float_compare(
                line.closing_qty, 0.0, precision_rounding=line.product_uom_id.rounding
            ) < 0:
                raise ValidationError(
                    _("Closing quantity is negative for %(product)s at %(location)s.",
                      product=line.product_id.display_name,
                      location=line.location_id.complete_name)
                )

    def _get_amount_allocations(self):
        self.ensure_one()
        if self.mode == "manual":
            return [
                (line, "cogs", line.difference)
                for line in self.line_ids
                if not self.currency_id.is_zero(line.difference)
            ]
        allocations = []
        for product in self.line_ids.product_id:
            lines = self.line_ids.filtered(lambda line: line.product_id == product)
            difference = lines[0].difference
            grn_qty = lines[0].grn_total_qty
            closing_lines = lines.filtered(lambda line: line.closing_qty > 0)
            cogs_lines = lines.filtered(lambda line: line.cogs_qty > 0)
            total_closing = sum(closing_lines.mapped("closing_qty"))
            total_cogs = sum(cogs_lines.mapped("cogs_qty"))
            has_closing = bool(closing_lines)
            has_cogs = bool(cogs_lines) and float_compare(
                grn_qty, total_closing, precision_rounding=product.uom_id.rounding
            ) > 0
            if has_closing and has_cogs:
                closing_total = self.currency_id.round(
                    difference * total_closing / grn_qty
                ) if grn_qty else 0.0
                cogs_total = difference - closing_total
            elif has_closing:
                closing_total, cogs_total = difference, 0.0
            elif has_cogs:
                closing_total, cogs_total = 0.0, difference
            else:
                continue
            allocations += self._allocate_amount(
                closing_lines, closing_total, "closing", "closing_qty"
            )
            allocations += self._allocate_amount(
                cogs_lines, cogs_total, "cogs", "cogs_qty"
            )
        return allocations

    def _allocate_amount(self, lines, total_amount, kind, quantity_field):
        if not lines or self.currency_id.is_zero(total_amount):
            return []
        total_quantity = sum(lines.mapped(quantity_field))
        remainder = total_amount
        allocations = []
        for line in lines[:-1]:
            amount = self.currency_id.round(
                total_amount * line[quantity_field] / total_quantity
            )
            allocations.append((line, kind, amount))
            remainder -= amount
        allocations.append((lines[-1], kind, remainder))
        return allocations

    def _create_and_post_entry(self):
        self.ensure_one()
        allocations = self._get_amount_allocations()
        if not allocations:
            raise UserError(_("There is no non-zero amount to post."))
        journals = set()
        move_line_commands = []
        svl_vals = []
        product_closing_values = defaultdict(float)
        for line, kind, amount in allocations:
            accounts = line.product_id.product_tmpl_id.get_product_accounts()
            valuation_account = accounts.get("stock_valuation")
            input_account = accounts.get("stock_input")
            journal = accounts.get("stock_journal")
            if kind == "closing":
                target_account = valuation_account
                account_label = _("Stock Valuation Account")
            elif self.mode == "manual":
                target_account = (
                    line.product_id.categ_id.property_cogs_shortage_account_categ_id
                )
                account_label = _("COGS Shortage Account")
            else:
                target_account = accounts.get("stock_output")
                account_label = _("Stock Output Account")
            if not all((target_account, input_account, journal)):
                missing = []
                if not target_account:
                    missing.append(account_label)
                if not input_account:
                    missing.append(_("Stock Input Account"))
                if not journal:
                    missing.append(_("Stock Journal"))
                raise UserError(
                    _(
                        "Please configure %(accounts)s for %(product)s.",
                        accounts=", ".join(missing),
                        product=line.product_id.display_name,
                    )
                )
            journals.add(journal.id)
            move_line_commands += self._prepare_aml_commands(
                line, kind, amount, target_account, input_account
            )
            if kind == "closing":
                product_closing_values[line.product_id] += amount
                svl_vals.append({
                    "company_id": self.company_id.id,
                    "product_id": line.product_id.id,
                    "description": _("Purchase stock revaluation %s") % self.name,
                    "quantity": 0.0,
                    "unit_cost": 0.0,
                    "value": amount,
                    "remaining_qty": 0.0,
                    "purchase_price_revaluation_bill_id": self.bill_id.id,
                    "purchase_stock_revaluation_line_id": line.id,
                    "purchase_price_revaluation_location_id": line.location_id.id,
                })
        if len(journals) != 1:
            raise UserError(_("All products must use the same Stock Journal."))
        svls = self.env["stock.valuation.layer"].sudo().create(svl_vals)
        move_vals = {
            "move_type": "entry",
            "journal_id": next(iter(journals)),
            "date": self.date,
            "ref": _("Purchase stock revaluation: %s") % self.name,
            "purchase_stock_revaluation_source_id": self.id,
            "purchase_price_revaluation_source_bill_id": self.bill_id.id,
            "line_ids": move_line_commands,
            "stock_valuation_layer_ids": [Command.set(svls.ids)],
        }
        if "res_branch_id" in self.bill_id._fields and self.bill_id.res_branch_id:
            move_vals["res_branch_id"] = self.bill_id.res_branch_id.id
        entry = self.env["account.move"].sudo().create(move_vals)
        entry._post()
        self._update_revalued_product_costs(product_closing_values)
        return entry

    def _prepare_aml_commands(self, line, kind, amount, target_account, input_account):
        label_values = {
            "reference": self.name,
            "product": line.product_id.display_name,
            "kind": _("Closing Inventory") if kind == "closing" else _("COGS"),
        }
        if line.location_id:
            label = _(
                "%(reference)s - %(product)s - %(kind)s - %(location)s",
                location=line.location_id.complete_name,
                **label_values,
            )
        else:
            label = _(
                "%(reference)s - %(product)s - %(kind)s",
                **label_values,
            )
        quantity = (
            line.closing_qty
            if kind == "closing"
            else line.cogs_qty if self.mode == "auto" else 0.0
        )
        common = {
            "name": label,
            "product_id": line.product_id.id,
            "quantity": quantity,
            "purchase_stock_revaluation_line_id": line.id,
            "purchase_price_revaluation_kind": kind,
            "purchase_price_revaluation_location_id": line.location_id.id,
        }
        target_vals = dict(common, account_id=target_account.id)
        input_vals = dict(common, account_id=input_account.id)
        if amount > 0:
            target_vals["debit"] = amount
            input_vals["credit"] = amount
        else:
            target_vals["credit"] = abs(amount)
            input_vals["debit"] = abs(amount)
        return [Command.create(target_vals), Command.create(input_vals)]

    def _update_revalued_product_costs(self, product_closing_values):
        closing_values = {product.id: value for product, value in product_closing_values.items()}
        products = self.env["product.product"].sudo().with_company(self.company_id).browse(closing_values)
        fifo_products = products.filtered(lambda product: product.cost_method == "fifo")
        layers_by_product = defaultdict(lambda: self.env["stock.valuation.layer"])
        if fifo_products:
            layers = self.env["stock.valuation.layer"].sudo().search([
                ("product_id", "in", fifo_products.ids),
                ("company_id", "=", self.company_id.id),
                ("remaining_qty", ">", 0),
            ], order="product_id, create_date, id")
            for layer in layers:
                layers_by_product[layer.product_id.id] |= layer
        for product in products:
            value = closing_values[product.id]
            if product.cost_method == "average":
                if not float_is_zero(
                    product.quantity_svl, precision_rounding=product.uom_id.rounding
                ):
                    product.with_context(disable_auto_svl=True).standard_price += (
                        value / product.quantity_svl
                    )
            elif product.cost_method == "fifo":
                layers = layers_by_product[product.id]
                total_qty = sum(layers.mapped("remaining_qty"))
                if not layers or float_is_zero(
                    total_qty, precision_rounding=product.uom_id.rounding
                ):
                    continue
                remainder = value
                for layer in layers[:-1]:
                    share = self.currency_id.round(value * layer.remaining_qty / total_qty)
                    layer.remaining_value += share
                    remainder -= share
                layers[-1].remaining_value += remainder
                product.with_context(disable_auto_svl=True).standard_price = (
                    sum(layers.mapped("remaining_value")) / total_qty
                )

    def action_view_entry(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "view_mode": "form",
            "res_id": self.entry_id.id,
        }

    def action_view_entries(self):
        self.ensure_one()
        entries = self.entry_id | self.reversal_entry_id
        action = self.env["ir.actions.actions"]._for_xml_id("account.action_move_journal_line")
        action["domain"] = [("id", "in", entries.ids)]
        return action


class PurchaseStockRevaluationLine(models.Model):
    _name = "purchase.stock.revaluation.line"
    _description = "Purchase Stock Revaluation Line"
    _order = "product_id, location_id, id"

    revaluation_id = fields.Many2one(
        "purchase.stock.revaluation",
        required=True,
        ondelete="cascade",
        index=True,
        check_company=True,
    )
    company_id = fields.Many2one(related="revaluation_id.company_id", store=True)
    currency_id = fields.Many2one(related="revaluation_id.currency_id")
    product_id = fields.Many2one(
        "product.product", required=True, index=True, check_company=True,
    )
    product_uom_id = fields.Many2one(related="product_id.uom_id")
    location_id = fields.Many2one(
        "stock.location", index=True, check_company=True,
    )
    bill_qty = fields.Float(digits="Product Unit of Measure", readonly=True)
    bill_price = fields.Monetary(readonly=True)
    bill_total_amount = fields.Monetary(readonly=True)
    grn_total_qty = fields.Float(digits="Product Unit of Measure", readonly=True, string="GRN Total Qty")
    grn_cost = fields.Monetary(readonly=True, string="GRN Cost")
    grn_total_cost = fields.Monetary(readonly=True, string="GRN Total Cost")
    system_cogs_qty = fields.Float(
        string="System COGS Qty", digits="Product Unit of Measure", readonly=True,
    )
    cogs_qty = fields.Float(
        string="Adjusted COGS Qty", digits="Product Unit of Measure",
    )
    closing_qty = fields.Float(
        string="Closing Qty", digits="Product Unit of Measure", readonly=True,
    )
    difference = fields.Monetary(readonly=True)
    closing_amount = fields.Monetary(compute="_compute_allocated_amounts")
    cogs_amount = fields.Monetary(compute="_compute_allocated_amounts", string="COGS Amount")

    @api.depends(
        "cogs_qty",
        "closing_qty",
        "difference",
        "grn_total_qty",
        "revaluation_id.line_ids.cogs_qty",
        "revaluation_id.line_ids.closing_qty",
    )
    def _compute_allocated_amounts(self):
        for line in self:
            line.closing_amount = 0.0
            line.cogs_amount = 0.0
        for revaluation in self.revaluation_id:
            for line, kind, amount in revaluation._get_amount_allocations():
                if line not in self:
                    continue
                if kind == "closing":
                    line.closing_amount = amount
                else:
                    line.cogs_amount = amount

    @api.constrains("cogs_qty")
    def _check_cogs_qty(self):
        for line in self:
            if float_compare(
                line.cogs_qty, 0.0, precision_rounding=line.product_uom_id.rounding
            ) < 0:
                raise ValidationError(_("Adjusted COGS quantity cannot be negative."))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if any(record.revaluation_id.state != "draft" for record in records):
            raise UserError(_("Lines can only be added to a draft revaluation."))
        return records

    def write(self, vals):
        if any(line.revaluation_id.state != "draft" for line in self):
            raise UserError(_("Lines can only be edited in draft."))
        allowed = {"cogs_qty"}
        if set(vals) - allowed and not self.env.context.get("recompute_revaluation_lines"):
            raise UserError(_("Only Adjusted COGS Qty can be edited manually."))
        return super().write(vals)

    def unlink(self):
        if any(line.revaluation_id.state != "draft" for line in self):
            raise UserError(_("Lines can only be deleted in draft."))
        return super().unlink()
