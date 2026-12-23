from odoo import api, fields, models


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = 'sale.advance.payment.inv'

    filter_picking_ids = fields.Many2many(
        'stock.picking',
        string="Filter"
    )

    selected_picking_ids = fields.Many2many(
        'stock.picking',
        'sale_advance_pick_rel',
        'sale_advance_id',
        'pick_id',
        string="Delivery(s)"
    )

    @api.onchange('sale_order_ids')
    def set_filter_picking_ids(self):
        origin_picking_ids = self.sale_order_ids._origin.sudo().picking_ids
        move_pick_ids = self.env['stock.picking']
        if self.sale_order_ids._origin.sudo().invoice_ids.filtered(lambda x: x.state != 'cancel').ref_picking_ids:
            move_pick_ids = self.sale_order_ids._origin.sudo().invoice_ids.filtered(lambda x: x.state != 'cancel').ref_picking_ids
        picking_ids = origin_picking_ids
        if origin_picking_ids and move_pick_ids:
            picking_ids = origin_picking_ids - move_pick_ids
        picking_ids = picking_ids.filtered(lambda x: x.state == 'done')
        if picking_ids:
            self.filter_picking_ids = [(6, 0, picking_ids.ids)]

    def _create_invoices(self, sale_orders):
        if self.selected_picking_ids and sale_orders:
            sale_orders.write({'selected_picking_ids': [(6, 0, self.selected_picking_ids.ids)]})
        else:
            sale_orders.write({'selected_picking_ids': None})
        res = super()._create_invoices(sale_orders=sale_orders)
        return res

