from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class MaterialRequisition(models.Model):
    _inherit = "account.move.line"

    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')

    @api.depends('product_id', 'quantity', 'product_uom_id')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.quantity, rec.product_uom_id)