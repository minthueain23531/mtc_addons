from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class PurchaseRequestLine(models.Model):
    _inherit = "material.inquiry.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)
    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')

    @api.depends('product_id', 'qty', 'product_uom_id')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.qty, rec.product_uom_id)
            # allowed = rec.product_id.product_tmpl_id.allow_uom_ids
            # if not allowed:
            #     rec.ground_qty = 0
            #     continue
            # base_uom = allowed[0]
            # if rec.product_uom_id == base_uom:
            #     target_uom = rec.product_id.uom_id
            # else:
            #     target_uom = base_uom
            #
            # rec.ground_qty = rec.product_uom_id._compute_quantity(
            #     rec.qty,
            #     target_uom
            # )

    @api.depends('product_uom_id')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('qty', 'product_uom_id')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.product_uom_id._compute_quantity(rec.qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
