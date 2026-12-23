from odoo import fields, models,api


class MaterialRequisition(models.Model):
    _inherit = "material.requisition.items"
    _description = 'Material Requisition Items'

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
