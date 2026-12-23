# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare
from datetime import datetime


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    packing_lists_id = fields.Many2one('packing.lists', string='Packing Lists')
    purchase_sequence_type_id = fields.Many2one('purchase.sequence.type', string="Purchase Sequence Type")
    is_tc_approve = fields.Boolean(string='Is TC Approve', default=False)
    car_no = fields.Char(string="Car No")
    use_transportation_charges = fields.Boolean(
        string='Use Transportation Charges',
        compute='_compute_use_transportation_charges'
    )
    vendor_address = fields.Char(string="Vendor Address")
    order_type = fields.Char(string="Order Type")
    request_type = fields.Char(string="Request Type")
    delivery_address = fields.Char(string="Address",related='partner_id.contact_address_complete')
    sales_types_id = fields.Many2one('sales.types', string='Sales Types')
    industry_ids = fields.Many2many(
        'res.partner.industry',
        string="Industry")
    team_id = fields.Many2one('crm.team', string='Sale Teams')
    is_resupply = fields.Boolean(
        string="Is Resupply",
        compute="_compute_is_resupply",
        store=True,
    )
    order_confirm_date = fields.Date(string='Order Confirm Date')

    @api.depends("picking_type_id")
    def _compute_is_resupply(self):
        for picking in self:
            picking.is_resupply = picking.picking_type_id.name == "Resupply Subcontractor"

    @api.depends('picking_type_id.use_transportation_charges')
    def _compute_use_transportation_charges(self):
        for record in self:
            record.use_transportation_charges = bool(record.picking_type_id.use_transportation_charges)

    def copy_data(self, default=None):
        default = dict(default or {})
        default.setdefault('is_tc_approve', False)
        return super(StockPicking, self).copy_data(default)

    def action_tc_approve(self):
        self.ensure_one()
        for picking in self:
            if not picking.tc_document_id:
                raise UserError('Please Assign TC Link Document')
            if picking.picking_type_id.code in ('incoming', 'internal',
                                                'outgoing') and picking.picking_type_id.use_transportation_charges:
                for move in picking.move_ids_without_package:
                    if move.tc_qty == 0:
                        raise UserError(_(
                            "TC Qty is missing for product '%s' in move line linked to Packing List. First fill TC Qty and then approve TC."
                        ) % move.product_id.display_name)
                if picking.state != 'assigned':
                    raise UserError(_('TC can approve only ready receipts'))
                self.write({'is_tc_approve': True})
        return super(StockPicking, self).action_tc_approve()

    def button_validate(self):
        """Override the validate button to enforce TC approval and quantity checks."""
        self._check_tc_quantities_before_validation()
        return super().button_validate()

    def _action_done(self):
        """Enforce TC quantity validation when Odoo completes the picking."""
        self._check_tc_quantities_before_validation()
        return super()._action_done()

    def _check_tc_quantities_before_validation(self):
        """Ensure TC Qty, Demand Qty, and Done Qty are valid before completion."""
        for picking in self:
            is_subcontract_resupply = (
                'subcontract_resupply_purchase_id' in picking._fields
                and bool(picking.subcontract_resupply_purchase_id)
            )

            # TC Approval Check
            if (
                    picking.picking_type_id.code in ('incoming', 'outgoing', 'internal')
                    and picking.picking_type_id.use_transportation_charges
            ):
                if not picking.is_tc_approve:
                    raise UserError(
                        _("You cannot validate this picking until TC is approved.")
                    )

            # TC Quantity Check
            if (
                    picking.picking_type_id.code in ('incoming', 'outgoing', 'internal')
                    and (
                        picking.picking_type_id.use_transportation_charges
                        or is_subcontract_resupply
                    )
            ):
                for move in picking.move_ids_without_package:
                    # TC Qty is missing
                    if float_compare(
                            move.tc_qty,
                            0.0,
                            precision_rounding=move.product_uom.rounding,
                    ) == 0:
                        raise UserError(_(
                            "TC Qty is missing for product '%s' in move line "
                            "linked to Packing List. First fill TC Qty and then "
                            "approve TC."
                        ) % move.product_id.display_name)

                    # All 3 quantities must be equal
                    if (
                            float_compare(
                                move.tc_qty,
                                move.product_uom_qty,
                                precision_rounding=move.product_uom.rounding,
                            ) != 0
                            or
                            float_compare(
                                move.tc_qty,
                                move.quantity,
                                precision_rounding=move.product_uom.rounding,
                            ) != 0
                    ):
                        raise ValidationError(_(
                            "Quantity mismatch for product '%s'.\n\n"
                            "TC Qty: %.2f\n"
                            "Demand Qty: %.2f\n"
                            "Done Qty: %.2f\n\n"
                            "TC Qty, Demand Qty, and Done Qty must be equal "
                            "before validation."
                        ) % (
                                                  move.product_id.display_name,
                                                  move.tc_qty,
                                                  move.product_uom_qty,
                                                  move.quantity,
                                              ))
