from odoo import models, fields, api, Command, _
from odoo.exceptions import ValidationError, UserError

class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    branch_id = fields.Many2one('res.branch',string='Branch')

    @api.onchange('requisition_id')
    def _onchange_requisition_id(self):
        super(PurchaseOrder, self)._onchange_requisition_id()
        if self.requisition_id:
            self.branch_id = self.requisition_id.res_branch_id

    def _prepare_invoice(self):
        """Extend to add branch to invoice"""
        invoice_vals = super()._prepare_invoice()
        invoice_vals.update({
            'res_branch_id': self.branch_id.id,
        })
        return invoice_vals

    def action_create_packing_lists(self):
        self.ensure_one()
        if self.state not in ('purchase', 'done'):
            raise UserError(_('Only confirmed purchase orders can create packing lists.'))

        receipt_lines = self.order_line.filtered(
            lambda line: line.product_id and not line.display_type and line.product_id.type != 'service'
        )
        if not receipt_lines:
            raise ValidationError(_('Nothing Left to Generate.'))

        for line in receipt_lines:
            line.pack_uom = line._get_default_pack_uom()
            line.generate_packing_qty = line.product_uom._compute_quantity(
                line.available_generate_packing_qty or 0.0,
                line.pack_uom,
                rounding_method='HALF-UP',
            )

        return {
            "type": "ir.actions.act_window",
            "name": _("Packing Lists"),
            "res_model": "purchase.order",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
            "views": [
                (
                    self.env.ref(
                        "innovix_branch.view_generate_packing_list_wizard"
                    ).id,
                    "form",
                )
            ],
        }

    def action_generate_packing_lists(self):
        self.ensure_one()

        order_lines = self.order_line.filtered(
            lambda line: line.generate_packing_qty > 0.0
            and line.product_id
            and not line.display_type
            and line.product_id.type != 'service'
        )
        if not order_lines:
            raise ValidationError(_('Nothing Left to Generate.'))

        for line in order_lines:
            max_generate_qty = (line.available_generate_packing_qty or 0.0) + (line.tolerance_amt or 0.0)
            pack_uom = line.pack_uom or line.product_uom
            max_generate_qty_in_pack_uom = line.product_uom._compute_quantity(
                max_generate_qty,
                pack_uom,
                rounding_method='HALF-UP',
            ) if line.product_uom and pack_uom else max_generate_qty
            if line.generate_packing_qty > max_generate_qty_in_pack_uom:
                raise UserError(_(
                    "Packed quantity cannot exceed the remaining quantity plus tolerance for product '%s'."
                ) % line.product_id.display_name)

        packing_list_vals = {
            'purchase_order_id': self.id,
            'purchase_sequence_type_id': self.purchase_sequence_type_id.id,
            'type': 'receipt',
            'partner_id': self.partner_id.id,
            'vendor_address': self.vendor_address,
            'warehouse_id': self.picking_type_id.warehouse_id.id if self.picking_type_id else False,
            'location_dest_id': self.picking_type_id.warehouse_id.lot_stock_id.id if self.picking_type_id and self.picking_type_id.warehouse_id else False,
            'order_type': self.order_type.name if self.order_type else '',
            'order_type_id': self.order_type.id if self.order_type else False,
            'request_type': self.request_type_ids,
            'res_branch_id': self.branch_id.id,
            'packing_lists_line_ids': [
                Command.create({
                    'product_id': line.product_id.id,
                    'uom_id': (line.pack_uom or line._get_default_pack_uom()).id,
                    'purchase_order_qty': line.product_qty,
                    'purchase_line_id': line.id,
                    'price_unit': line.price_unit,
                    'remark': line.remark,
                    'packing_qty': line.generate_packing_qty,
                    'original_uom': (line.pack_uom or line._get_default_pack_uom()).id,
                    'original_qty': line.generate_packing_qty,
                })
                for line in order_lines
            ],
        }

        if not packing_list_vals['warehouse_id']:
            raise ValidationError(_('No picking type warehouse found for this purchase order.'))
        if not packing_list_vals['location_dest_id']:
            raise ValidationError(_('No destination location found for this purchase order.'))

        packing_list = self.env['packing.lists'].create(packing_list_vals)
        order_lines.write({'generate_packing_qty': 0.0})
        if self.branch_id:
            packing_list.res_branch_id = self.branch_id.id

        return {
            'type': 'ir.actions.act_window',
            'name': _('Packing Lists'),
            'res_model': 'packing.lists',
            'res_id': packing_list.id,
            'view_mode': 'form',
            'target': 'current',
        }
