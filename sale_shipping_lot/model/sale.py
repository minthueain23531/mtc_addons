# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools import float_compare, float_repr


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    reserve_lot_ids = fields.Many2many('stock.lot', string="Lot Serial")
    show_reserve_lot = fields.Boolean(string="Show Lot", compute='_compute_show_reserve_lot')
    loc_id = fields.Many2one('stock.location', string="Location", compute='get_shipping_location_id')
    onhand_qty_by_lot = fields.Float(string='On hand by Lot',digits='Product Unit of Measure', compute='_compute_onhand_qty_by_lot', store=True)
    select_lot_ids = fields.Many2many('stock.lot', 'sale_select_lot_rel', 'sale_id', 'lot_id', string="Lot Serial")
    allow_lot_ids = fields.Many2many('stock.lot', 'allow_sale_select_lot_rel', 'sale_line_id', 'lot_id', string="Filter", compute='_compute_allow_lot_ids')

    def not_allow_generate(self):
        return super().not_allow_generate() or self.reserve_lot_ids

    @api.onchange('select_lot_ids')
    def onchange_select_lot_ids(self):
        for rec in self:
            qty = 0.0
            if rec.select_lot_ids:
                qty = rec.get_total_lot_qty(rec.select_lot_ids)
            rec.generate_ship_qty = qty

    @api.depends(
        'reserve_lot_ids',
        'packing_lists_line_ids.org_lot_ids',
        'packing_lists_line_ids.packing_lists_id.state',
    )
    def _compute_allow_lot_ids(self):
        for rec in self:
            allow_lots = self.env['stock.lot']

            if rec.reserve_lot_ids:
                used_lines = rec.packing_lists_line_ids.filtered(
                    lambda line: line.org_lot_ids and line.packing_lists_id.state != 'cancel'
                )
                used_lots = used_lines.mapped('org_lot_ids')
                allow_lots = rec.reserve_lot_ids - used_lots
            rec.allow_lot_ids = allow_lots

    @api.depends('reserve_lot_ids', 'reserve_lot_ids.product_id')
    def _compute_onhand_qty_by_lot(self):
        for line in self:
            line.onhand_qty_by_lot = sum(
                line.reserve_lot_ids.mapped('product_qty')
            )


    @api.constrains('reserve_lot_ids', 'sale_qty', 'sale_uom_id')
    def _check_lot_insufficient_stock(self):
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
        for line in self:
            if line.product_id.type != 'consu' or line.loc_id.usage not in ['internal'] or not line.reserve_lot_ids:
                continue
            available_qty = 0.0
            for lot in line.reserve_lot_ids:
                available_qty += self.env['stock.quant']._get_available_quantity(
                    line.product_id,
                    line.loc_id,
                    lot_id=lot,
            )
            usage_qty = line.sale_uom_id._compute_quantity(line.sale_qty, line.product_id.uom_id, rounding_method='HALF-UP')

            if float_compare(usage_qty, available_qty, precision_digits=precision) > 0:

                raise ValidationError(_(
                    "Insufficient stock for %s\nAvailable: %s, Required: %s"
                ) % (
                    line.product_id.display_name,
                    float_repr(available_qty, precision),
                    float_repr(usage_qty, precision)
                ))

    @api.onchange('reserve_lot_ids')
    def onchange_reserve_lot_ids(self):
        for rec in self:
            qty = 0.0
            if rec.reserve_lot_ids:
                for reserve in rec.reserve_lot_ids.filtered(lambda x: x.product_qty > 0.0):
                    if reserve.product_uom_id:
                        qty += reserve.product_uom_id._compute_quantity(reserve.product_qty, rec.sale_uom_id, rounding_method='DOWN')
            rec.sale_qty = qty

    def get_total_lot_qty(self, lot_ids):
        qty = 0.0
        if lot_ids:
            for reserve in lot_ids.filtered(lambda x: x.product_qty > 0.0):
                if reserve.product_uom_id:
                    qty += reserve.product_uom_id._compute_quantity(reserve.product_qty, self.sale_uom_id, rounding_method='DOWN')
        return qty


    @api.onchange('product_id', 'shipping_warehouse_id')
    def get_shipping_location_id(self):
        for rec in self:
            rec.loc_id = rec.shipping_warehouse_id.lot_stock_id.id

    @api.onchange('product_id')
    def _compute_show_reserve_lot(self):
        for rec in self:
            rec.show_reserve_lot = rec.product_id.tracking == 'lot'