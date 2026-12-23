from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1, store=True)
    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')
    is_sale_uom = fields.Boolean('Is Sale Uom', compute='_compute_is_sale_uom')
    is_lot_product = fields.Boolean(
        string="Is Lot Product",
        compute="_compute_is_lot_product",
    )

    @api.depends("product_id", "product_id.tracking")
    def _compute_is_lot_product(self):
        for line in self:
            line.is_lot_product = line.product_id.tracking == "lot"

    # @api.onchange('product_id')
    # def onchange_product_set_uom_to_sale_uom(self):
    #     if self.product_id:
    #         self.sale_uom_id = self.product_id.sale_uom_id.id

    @api.onchange('sale_uom_id', 'sale_qty')
    def onchange_sale_uom_id_set_to_doc_qty(self):
        if self.sale_uom_id and self.sale_qty and self.product_uom:
            self.product_uom_qty = self.sale_uom_id._compute_quantity(self.sale_qty, self.product_uom, rounding_method='HALF-UP')


    def _compute_is_sale_uom(self):
        for rec in self:
            rec.is_sale_uom = True if rec.product_id.sale_uom_id else False
            # if rec.order_id.state in ('draft', 'sent') and not rec.order_id.parent_sale_order_id:
            #     if rec.product_id.sale_uom_id:
            #         rec.product_uom = rec.product_id.sale_uom_id.id

    # @api.onchange('product_id')
    # def _onchange_product_id(self):
    #     self._compute_is_sale_uom()

    @api.depends('product_id', 'sale_qty', 'sale_uom_id')
    def _compute_ground_qty(self):
        for rec in self:
            # if rec.product_uom == rec.sale_uom_id:
            #
            #     rec.ground_qty = rec.sale_qty
            # else:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.sale_qty, rec.sale_uom_id)
            # allowed = rec.product_id.product_tmpl_id.allow_uom_ids
            # if not allowed:
            #     rec.ground_qty = 0
            #     continue
            # base_uom = allowed[0]
            # if rec.product_uom == base_uom:
            #     target_uom = rec.product_id.uom_id
            # else:
            #     target_uom = base_uom
            #
            # rec.ground_qty = rec.product_uom._compute_quantity(
            #     rec.product_uom_qty,
            #     target_uom
            # )

    @api.depends('product_uom')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('product_uom_qty', 'product_uom')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.product_uom._compute_quantity(rec.product_uom_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
