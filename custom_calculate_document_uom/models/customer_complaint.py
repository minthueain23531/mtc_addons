from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class CustomerComplaintLine(models.Model):
    _inherit = "customer.complaint.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)

    @api.depends('product_uom_id')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('quantity', 'product_uom', 'product_id', 'product_id.uom_id')
    def _compute_base_qty(self):
        for rec in self:
            if rec.product_uom and rec.product_id.uom_id:
                rec.base_qty = rec.product_uom._compute_quantity(
                    rec.quantity,
                    rec.product_id.uom_id,
                    rounding_method='HALF-UP',
                )
            else:
                rec.base_qty = 0.0