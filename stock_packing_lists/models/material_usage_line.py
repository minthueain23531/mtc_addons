from odoo import fields, models, api, _


class MaterialUsageLine(models.Model):
    _inherit = "material.usage.line"

    hide_sale_qty_uom = fields.Boolean(
        compute='_compute_hide_sale_qty_uom'
    )

    @api.depends(
        'product_id.product_tmpl_id',
        'product_id.product_tmpl_id.inventory_uom_id',
        'product_id.product_tmpl_id.inventory_uom_id.is_ton_only'
    )
    def _compute_hide_sale_qty_uom(self):
        for line in self:
            line.hide_sale_qty_uom = bool(
                line.product_id.product_tmpl_id
                and line.product_id.product_tmpl_id.inventory_uom_id
                and line.product_id.product_tmpl_id.inventory_uom_id.is_ton_only
            )
