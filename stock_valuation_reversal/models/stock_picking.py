from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero


class StockPicking(models.Model):
    _inherit = "stock.picking"

    is_valuation_reversal = fields.Boolean(
        string="Valuation Reversal",
        copy=False,
        index=True,
        readonly=True,
    )
    valuation_reversal_source_picking_id = fields.Many2one(
        "stock.picking",
        string="Reversal Source Transfer",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    valuation_reversal_picking_ids = fields.One2many(
        "stock.picking",
        "valuation_reversal_source_picking_id",
        string="Valuation Reversals",
        readonly=True,
    )
    valuation_reversal_count = fields.Integer(
        compute="_compute_valuation_reversal_count",
        string="Reversal Count",
    )
    valuation_reversal_applied = fields.Boolean(
        string="Exact Reversal Valuation Applied",
        copy=False,
        index=True,
        readonly=True,
    )
    show_standard_return = fields.Boolean(compute="_compute_show_standard_return")

    @api.depends("state", "return_id", "is_valuation_reversal")
    def _compute_show_standard_return(self):
        existing_returns = self.env["stock.picking"].search([
            ("return_id", "in", self.ids),
            ("state", "!=", "cancel"),
        ])
        returned_picking_ids = set(existing_returns.mapped("return_id").ids)
        for picking in self:
            request_type = getattr(picking, "request_type_id", False)
            picking.show_standard_return = bool(
                picking.state == "done"
                and not picking.return_id
                and picking.id not in returned_picking_ids
                and not picking.is_valuation_reversal
                and request_type
                and getattr(request_type, "is_service_sub_con", False)
            )

    def _compute_valuation_reversal_count(self):
        counts = dict(
            self.env["stock.picking"]._read_group(
                [("valuation_reversal_source_picking_id", "in", self.ids)],
                ["valuation_reversal_source_picking_id"],
                ["__count"],
            )
        )
        for picking in self:
            picking.valuation_reversal_count = counts.get(picking, 0)

    def _check_grn_reversal_posted_bills(self):
        """Called on source receipts, never on ordinary return operations."""
        receipts = self.filtered(
            lambda p: p.picking_type_code == "incoming"
            and p.location_id.usage == "supplier"
            and p.packing_lists_id
            and p.packing_lists_id.type == "receipt"
        )
        if not receipts:
            return
        # Search the bill link, not packing.move_id (which cancellation clears).
        # sudo ensures inventory users cannot bypass the guard through bill ACLs.
        bills = self.env["account.move"].sudo().search([
            ("packing_lists_id", "in", receipts.packing_lists_id.ids),
            ("company_id", "in", receipts.company_id.ids),
            ("move_type", "=", "in_invoice"),
            ("state", "=", "posted"),
        ])
        by_packing = bills.grouped("packing_lists_id")
        for receipt in receipts:
            related = by_packing.get(receipt.packing_lists_id, bills.browse()).filtered(
                lambda bill: bill.company_id == receipt.company_id
            )
            if related:
                raise UserError(_(
                    "Cannot reverse GRN %(grn)s: Packing List %(packing)s has "
                    "posted Vendor Bill(s): %(bills)s.",
                    grn=receipt.display_name,
                    packing=receipt.packing_lists_id.display_name,
                    bills=", ".join(related.mapped("name")),
                ))

    def _check_reversal_source_posted_bills(self):
        self.filtered("is_valuation_reversal").mapped(
            "valuation_reversal_source_picking_id"
        )._check_grn_reversal_posted_bills()

    def _action_done(self):
        # Also covers standard Validate, deferred wizards and direct completion.
        self._check_reversal_source_posted_bills()
        return super()._action_done()

    def action_open_valuation_reversal_wizard(self):
        self.ensure_one()
        if self.state != "done":
            raise UserError(_("Only a completed transfer can be reversed."))
        # if self.picking_type_code not in ("incoming", "outgoing"):
        #     raise UserError(_("Exact valuation reversal is available only for receipts and deliveries."))
        self._check_grn_reversal_posted_bills()
        candidate_moves = self.move_ids.filtered(
            lambda move: move.state == "done" and move.product_id.is_storable
        )
        if not candidate_moves:
            raise UserError(_("This transfer has no valued storable products to reverse."))
        action = self.env["ir.actions.actions"]._for_xml_id("stock.act_stock_return_picking")
        action["context"] = {
            "active_id": self.id,
            "active_ids": self.ids,
            "active_model": self._name,
            "valuation_reversal_mode": True,
        }
        return action

    def action_view_valuation_reversals(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("stock.action_picking_tree_all")
        reversals = self.valuation_reversal_picking_ids
        if len(reversals) == 1:
            action.update({"view_mode": "form", "res_id": reversals.id, "views": [(False, "form")]})
        else:
            action["domain"] = [("id", "in", reversals.ids)]
        return action

    def action_validate_valuation_reversal(self):
        self.ensure_one()
        if not self.is_valuation_reversal:
            raise UserError(_("This transfer is not an exact valuation reversal."))
        if self.valuation_reversal_applied:
            raise UserError(_("Exact reversal valuation has already been applied."))

        self._check_reversal_source_posted_bills()
        reversal_moves = self.move_ids.filtered(lambda move: move.state not in ("done", "cancel"))
        self._validate_reversal_move_links(reversal_moves)
        result = self.with_context(skip_backorder=True).button_validate()
        if self.state != "done":
            return self._prepare_valuation_reversal_resume_action(result)

        self._apply_exact_reversal_valuation()
        return result

    def _prepare_valuation_reversal_resume_action(self, result):
        """Resume this wrapper after a deferred Payment Approval validation."""
        self.ensure_one()
        if not isinstance(result, dict) or result.get("res_model") != "payment.approval":
            return result

        approval_context = dict(result.get("context") or {})
        approval_context["default_action"] = (
            'self.env["stock.picking"].browse(%d)'
            '.with_context(rollback=True)'
            '.action_validate_valuation_reversal()' % self.id
        )
        result["context"] = approval_context
        return result

    def _validate_reversal_move_links(self, moves):
        missing_source = moves.filtered(
            lambda move: move.product_id.is_storable and not move.valuation_reversal_source_move_id
        )
        if missing_source:
            raise ValidationError(
                _("Every storable reversal move must be linked to its source stock move.")
            )
        invalid_company = moves.filtered(
            lambda move: move.valuation_reversal_source_move_id.company_id != move.company_id
        )
        if invalid_company:
            raise ValidationError(_("A reversal and its source move must belong to the same company."))

    def _apply_exact_reversal_valuation(
        self, moves=None, reversal_layers_by_move=None, finalize=True
    ):
        self.ensure_one()
        if finalize and self.valuation_reversal_applied:
            return

        if moves is None:
            moves = self.move_ids.filtered(
                lambda move: move.state == "done"
                and move.product_id.is_storable
                and move.valuation_reversal_source_move_id
            )
        self._validate_reversal_move_links(moves)

        # Standard and FIFO retain the normal Odoo valuation, including reversals.
        moves = moves.filtered(
            lambda move: move.with_company(move.company_id).product_id.cost_method == "average"
        )
        source_moves = moves.valuation_reversal_source_move_id.sudo()
        source_layers_by_move = self._get_effective_layers_by_move(source_moves)
        if reversal_layers_by_move is None:
            reversal_layers_by_move = self._get_effective_layers_by_move(moves.sudo())
        for move in moves:
            source_move = move.valuation_reversal_source_move_id
            source_layers = source_layers_by_move[source_move.id]
            reversal_layers = reversal_layers_by_move[move.id]
            source_qty = sum(source_layers.filtered(lambda layer: layer.quantity).mapped("quantity"))
            reversal_qty = sum(reversal_layers.filtered(lambda layer: layer.quantity).mapped("quantity"))
            rounding = move.product_id.uom_id.rounding
            # Internal-to-internal transfers do not create valuation layers.
            # There is nothing to revalue for their reversal, even if the
            # original linked move also has no valued quantity.
            if float_is_zero(reversal_qty, precision_rounding=rounding):
                continue
            if float_is_zero(source_qty, precision_rounding=rounding):
                raise ValidationError(
                    _("Source move %(move)s has no reversible valuation quantity.", move=source_move.display_name)
                )

            source_value = sum(source_layers.mapped("value"))
            current_value = sum(reversal_layers.mapped("value"))
            desired_value = move.company_id.currency_id.round(
                -source_value * (abs(reversal_qty) / abs(source_qty))
            )
            difference = move.company_id.currency_id.round(desired_value - current_value)
            move.sudo().write({
                "valuation_reversal_target_value": desired_value,
                "valuation_reversal_adjustment_value": difference,
            })
            if move.company_id.currency_id.is_zero(difference):
                continue
            self._replace_reversal_layer_value(move, reversal_layers, desired_value, difference)

        if finalize:
            self.sudo().write({"valuation_reversal_applied": True})
            self.message_post(
                body=_("Reversal completed: source valuation for AVCO; default valuation for Standard/FIFO."),
                subtype_xmlid="mail.mt_note",
            )

    def _get_effective_layers_by_move(self, moves):
        result = defaultdict(lambda: self.env["stock.valuation.layer"])
        roots = self.env["stock.valuation.layer"].sudo().search(
            [("stock_move_id", "in", moves.ids)], order="id"
        )
        for root in roots:
            result[root.stock_move_id.id] |= root

        descendants = roots
        seen = roots
        root_move_by_layer_id = {root.id: root.stock_move_id.id for root in roots}
        while descendants:
            children = self.env["stock.valuation.layer"].sudo().search(
                [("stock_valuation_layer_id", "in", descendants.ids), ("id", "not in", seen.ids)],
                order="id",
            )
            if not children:
                break
            for child in children:
                move_id = root_move_by_layer_id.get(child.stock_valuation_layer_id.id)
                if move_id:
                    root_move_by_layer_id[child.id] = move_id
                    result[move_id] |= child
            seen |= children
            descendants = children
        return result

    def _replace_reversal_layer_value(self, move, layers, desired_value, difference):
        quantity_layers = layers.filtered(lambda layer: layer.quantity)
        if len(quantity_layers) != 1:
            raise ValidationError(
                _(
                    "Reversal move %(move)s must have exactly one quantity valuation layer; "
                    "found %(count)s.",
                    move=move.display_name,
                    count=len(quantity_layers),
                )
            )

        root = quantity_layers
        child_value = sum((layers - root).mapped("value"))
        root_value = move.company_id.currency_id.round(desired_value - child_value)
        if root.account_move_id:
            raise ValidationError(
                _(
                    "Exact reversal valuation must be applied before its journal entry is posted."
                )
            )

        root.sudo().write({
            "value": root_value,
            "unit_cost": abs(root_value / root.quantity),
        })
        self._synchronize_reversal_cost_state(move, difference)

    def _synchronize_reversal_cost_state(self, move, difference):
        product = move.product_id.sudo().with_company(move.company_id)
        cost_method = product.cost_method
        if cost_method == "average":
            quantity = product.quantity_svl
            if not float_is_zero(quantity, precision_rounding=product.uom_id.rounding):
                product.with_context(disable_auto_svl=True).standard_price = product.value_svl / quantity
            return
        if cost_method != "fifo":
            return

        root_layers = move.stock_valuation_layer_ids.filtered(
            lambda layer: not layer.is_valuation_reversal_adjustment and layer.quantity > 0
        )
        if root_layers:
            root = root_layers[:1]
            if float_compare(
                root.remaining_value + difference,
                0.0,
                precision_rounding=move.company_id.currency_id.rounding,
            ) < 0:
                raise ValidationError(
                    _("The exact reversal would make a FIFO layer's remaining value negative.")
                )
            root.sudo().remaining_value += difference
        else:
            candidates = self.env["stock.valuation.layer"].sudo().search(
                [
                    ("product_id", "=", product.id),
                    ("company_id", "=", move.company_id.id),
                    ("remaining_qty", ">", 0),
                ],
                order="create_date, id",
            )
            total_qty = sum(candidates.mapped("remaining_qty"))
            if candidates and not float_is_zero(total_qty, precision_rounding=product.uom_id.rounding):
                remainder = difference
                for candidate in candidates[:-1]:
                    share = move.company_id.currency_id.round(difference * candidate.remaining_qty / total_qty)
                    if float_compare(
                        candidate.remaining_value + share,
                        0.0,
                        precision_rounding=move.company_id.currency_id.rounding,
                    ) < 0:
                        raise ValidationError(
                            _("The exact reversal would make a FIFO layer's remaining value negative.")
                        )
                    candidate.remaining_value += share
                    remainder -= share
                if float_compare(
                    candidates[-1].remaining_value + remainder,
                    0.0,
                    precision_rounding=move.company_id.currency_id.rounding,
                ) < 0:
                    raise ValidationError(
                        _("The exact reversal would make a FIFO layer's remaining value negative.")
                    )
                candidates[-1].remaining_value += remainder

        candidates = self.env["stock.valuation.layer"].sudo().search(
            [
                ("product_id", "=", product.id),
                ("company_id", "=", move.company_id.id),
                ("remaining_qty", ">", 0),
            ]
        )
        remaining_qty = sum(candidates.mapped("remaining_qty"))
        if not float_is_zero(remaining_qty, precision_rounding=product.uom_id.rounding):
            product.with_context(disable_auto_svl=True).standard_price = (
                sum(candidates.mapped("remaining_value")) / remaining_qty
            )
