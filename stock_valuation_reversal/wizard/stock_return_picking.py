from odoo import _, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare


class StockReturnPicking(models.TransientModel):
    _inherit = "stock.return.picking"

    def action_create_returns(self):
        """Keep the MR as the source document on service subcontract returns."""
        action = super().action_create_returns()
        self._set_service_subcontract_return_origin(action)
        return action

    def action_create_returns_all(self):
        action = super().action_create_returns_all()
        self._set_service_subcontract_return_origin(action)
        return action

    def _set_service_subcontract_return_origin(self, action):
        self.ensure_one()
        source = self.picking_id
        request_type = getattr(source, "request_type_id", False)
        mr = getattr(source, "mr_id", False)
        if not (
            request_type
            and getattr(request_type, "is_service_sub_con", False)
            and mr
            and action.get("res_id")
        ):
            return
        returned_picking = self.env["stock.picking"].browse(action["res_id"])
        returned_picking.sudo().write({"origin": mr.name})

    def action_create_valuation_reversal(self):
        self.ensure_one()
        self.picking_id._check_grn_reversal_posted_bills()
        selected_lines = self.product_return_moves.filtered("quantity")
        self._validate_valuation_reversal_quantities(selected_lines)
        return self._finalize_valuation_reversal(self.action_create_returns())

    def action_create_all_valuation_reversal(self):
        self.ensure_one()
        self.picking_id._check_grn_reversal_posted_bills()
        action = self.action_create_returns_all()
        reversal = self.env["stock.picking"].browse(action["res_id"])
        self._validate_created_valuation_reversal(reversal)
        return self._mark_valuation_reversal(reversal, action)

    def _finalize_valuation_reversal(self, action):
        reversal = self.env["stock.picking"].browse(action["res_id"])
        self._validate_created_valuation_reversal(reversal)
        return self._mark_valuation_reversal(reversal, action)

    def _validate_valuation_reversal_quantities(self, lines):
        for line in lines:
            available = self._get_available_valuation_reversal_quantity(line.move_id)
            if float_compare(
                line.quantity,
                available,
                precision_rounding=line.uom_id.rounding,
            ) > 0:
                raise ValidationError(
                    _(
                        "The reversal quantity for %(product)s cannot exceed "
                        "%(available)s %(uom)s.",
                        product=line.product_id.display_name,
                        available=available,
                        uom=line.uom_id.display_name,
                    )
                )

    def _validate_created_valuation_reversal(self, reversal):
        for move in reversal.move_ids:
            source = move.origin_returned_move_id
            if not source:
                continue
            available = self._get_available_valuation_reversal_quantity(source)
            if float_compare(
                move.product_uom_qty,
                available,
                precision_rounding=move.product_uom.rounding,
            ) > 0:
                raise ValidationError(
                    _(
                        "The reversal quantity for %(product)s cannot exceed "
                        "%(available)s %(uom)s.",
                        product=move.product_id.display_name,
                        available=available,
                        uom=move.product_uom.display_name,
                    )
                )

    def _get_available_valuation_reversal_quantity(self, move):
        reversed_quantity = sum(
            move.valuation_reversal_move_ids.filtered(
                lambda reversal: reversal.state != "cancel"
            ).mapped("product_uom_qty")
        )
        return max(move.quantity - reversed_quantity, 0.0)

    def _mark_valuation_reversal(self, reversal, action):
        source_picking = self.picking_id
        request_type = getattr(source_picking, "request_type_id", False)
        source_name = source_picking.name
        source_origin = source_picking.origin or ""
        if (
            request_type
            and getattr(request_type, "is_service_sub_con", False)
            and getattr(source_picking, "mr_id", False)
        ):
            mr = source_picking.mr_id
            # A return transfer points back to the original subcontract transfer.
            # Use that transfer's name so repeated reversals don't nest origins.
            source_name = (source_picking.return_id or source_picking).name
            source_origin = mr.name
        reversal.sudo().write({
            "is_valuation_reversal": True,
            "valuation_reversal_source_picking_id": self.picking_id.id,
            "valuation_reversal_applied": False,
            "origin": _(
                "Return of %(source_name)s, %(source_origin)s",
                source_name=source_name,
                source_origin=source_origin,
            ),
        })
        for move in reversal.move_ids:
            source = move.origin_returned_move_id
            if source:
                move.sudo().write({
                    "valuation_reversal_source_move_id": source.id,
                    "to_refund": True,
                })
        action.update({
            "name": _("Returned Picking"),
            "context": {"form_view_initial_mode": "edit"},
        })
        return action


class StockReturnPickingLine(models.TransientModel):
    _inherit = "stock.return.picking.line"

    def _prepare_move_default_values(self, new_picking):
        """Return subcontracted stock from the exact destination of its source move."""
        values = super()._prepare_move_default_values(new_picking)
        source_move = self.move_id
        source_picking = source_move.picking_id
        request_type = getattr(source_picking, "request_type_id", False)
        if request_type and getattr(request_type, "is_service_sub_con", False):
            values.update({
                "location_id": source_move.location_dest_id.id,
                "location_dest_id": source_move.location_id.id,
            })
        return values
