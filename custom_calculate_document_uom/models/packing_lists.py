from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class PackingListsLine(models.Model):
    _inherit = "packing.lists.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)
    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')
    is_sale_uom = fields.Boolean('Is Sale Uom', compute='_compute_is_sale_uom')
    sale_qty = fields.Float(string="Sale Qty", digits='Product Unit of Measure')
    sale_uom_id = fields.Many2one('uom.uom', string="Sale UOM", related='product_id.sale_uom_id')

    def _compute_is_sale_uom(self):
        for rec in self:
            rec.is_sale_uom = True if rec.product_id.sale_uom_id and rec.packing_lists_id.type == 'delivery' else False
            # if rec.packing_lists_id.state in ('draft') and rec.packing_lists_id.type == 'delivery':
            #     if rec.product_id.sale_uom_id:
            #         rec.uom_id = rec.product_id.sale_uom_id.id

    @api.onchange('product_id')
    def _onchange_product_id(self):
        self._compute_is_sale_uom()

    @api.depends('product_id', 'packing_qty', 'uom_id')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.packing_qty, rec.uom_id)
            # allowed = rec.product_id.product_tmpl_id.allow_uom_ids
            # if not allowed:
            #     rec.ground_qty = 0
            #     continue
            # base_uom = allowed[0]
            # if rec.uom_id == base_uom:
            #     target_uom = rec.product_id.uom_id
            # else:
            #     target_uom = base_uom
            #
            # rec.ground_qty = rec.uom_id._compute_quantity(
            #     rec.packing_qty,
            #     target_uom
            # )

    @api.depends('uom_id')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('packing_qty', 'uom_id')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.uom_id._compute_quantity(rec.packing_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
