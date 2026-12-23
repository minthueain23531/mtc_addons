# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools import float_compare


class SaleOrder(models.Model):
    _inherit = "sale.order"

    stock_reserve_ids = fields.Many2many('stock.reserve', string="Reserves", copy=False)

    def action_confirm(self):
        res = super(SaleOrder, self).action_confirm()
        sale_id = self
        if sale_id:
            if sale_id.stock_reserve_ids and sale_id.mrp_production_ids:
                mrp_users = self.env.ref('mrp.group_mrp_user').users
                if mrp_users:
                    reserve_nos = ','.join([i.name for i in sale_id.stock_reserve_ids])
                    mo_nos = ','.join([i.name for i in sale_id.mrp_production_ids])
                    msg = f"{reserve_nos} is ready to use at MO. {mo_nos}"
                    self.env['res.users']._notify_channel('info', msg, 'RESERVE TESTING NOTIFICATION', False, mrp_users.partner_id, action=None, params=None, model='sale.order', res_id=sale_id.id)
        return res


# class SaleOrderLine(models.Model):
#     _inherit = "sale.order.line"
#
#     reserve_lot_ids = fields.Many2many('stock.lot', string="Lot Serial")
#     show_reserve_lot = fields.Boolean(string="Show Lot", compute='_compute_show_reserve_lot')
#     loc_id = fields.Many2one('stock.location', string="Location", compute='get_shipping_location_id')
#     onhand_qty_by_lot = fields.Float(string='On hand by Lot',digits='Product Unit of Measure', compute='_compute_onhand_qty_by_lot', store=True)
#
#     @api.depends('reserve_lot_ids', 'reserve_lot_ids.product_id')
#     def _compute_onhand_qty_by_lot(self):
#         for line in self:
#             line.onhand_qty_by_lot = sum(
#                 line.reserve_lot_ids.mapped('product_qty')
#             )
#
#
#     @api.constrains('reserve_lot_ids', 'sale_qty', 'sale_uom_id')
#     def _check_lot_insufficient_stock(self):
#         for line in self:
#             if line.product_id.type != 'consu' or line.loc_id.usage not in ['internal'] or not line.reserve_lot_ids:
#                 continue
#             available_qty = 0.0
#             for lot in line.reserve_lot_ids:
#                 available_qty += self.env['stock.quant']._get_available_quantity(
#                     line.product_id,
#                     line.loc_id,
#                     lot_id=lot,
#                 )
#             usage_qty = line.sale_uom_id._compute_quantity(line.sale_qty, line.product_id.uom_id, rounding_method='HALF-UP')
#
#             if float_compare(usage_qty, available_qty, precision_rounding=line.product_uom.rounding) > 0:
#                 raise ValidationError(_(
#                     "Insufficient stock for %s\nAvailable: %s, Required: %s"
#                 ) % (
#                     line.product_id.display_name,
#                     available_qty,
#                     usage_qty
#                 ))
#
#     @api.onchange('reserve_lot_ids')
#     def onchange_reserve_lot_ids(self):
#         for rec in self:
#             qty = 0.0
#             if rec.reserve_lot_ids:
#                 for reserve in rec.reserve_lot_ids.filtered(lambda x: x.product_qty > 0.0):
#                     if reserve.product_uom_id:
#                         qty += reserve.product_uom_id._compute_quantity(reserve.product_qty, rec.sale_uom_id, rounding_method='DOWN')
#             rec.sale_qty = qty
#
#     @api.onchange('product_id', 'shipping_warehouse_id')
#     def get_shipping_location_id(self):
#         for rec in self:
#             rec.loc_id = rec.shipping_warehouse_id.lot_stock_id.id
#
#     @api.onchange('product_id')
#     def _compute_show_reserve_lot(self):
#         for rec in self:
#             rec.show_reserve_lot = rec.product_id.tracking == 'lot'
