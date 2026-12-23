from odoo import api, fields, models, Command, _
from odoo.exceptions import UserError, ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    ref_picking_ids = fields.Many2many(
        'stock.picking',
        'move_pick_rel',
        'move_id',
        'pick_id',
        string="Delivery(s)"
    )
    filter_picking_ids = fields.Many2many(
        'stock.picking',
        string="Filter",
        compute='compute_filter_picking_ids'
    )
    do_delivery_date = fields.Date(string="Delivery Date")
    #override
    delivery_date = fields.Date(
        string='Delivery Date',
        copy=False,
        store=True,
        readonly=True,
    )
    order_confirm_date = fields.Date(string='Order Confirm Date')

    def compute_filter_picking_ids(self):
        for rec in self:
            picking_ids = None
            if rec.line_ids.sale_line_ids.order_id:
                picking_ids = rec.line_ids.sale_line_ids.order_id.picking_ids.ids
            if picking_ids:
                rec.filter_picking_ids = [(6, 0, picking_ids)]
            else:
                rec.filter_picking_ids = None


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    return_lot_id = fields.Many2one(
        'stock.lot',
        string='Return Lot',
        copy=False,
    )

    lot_no = fields.Char(
        string="Lots No",
        compute="_compute_lot_no",
        store=False,
    )
    onhand_qty_by_lot = fields.Float(string='On hand by Lot', digits='Product Unit of Measure',
                                     compute='_compute_onhand_qty_by_lot', store=True)

    @api.depends('product_id', 'move_id', 'return_lot_id')
    def _compute_lot_no(self):
        for line in self:
            # Credit Note: use lot carried from Sale Return
            if line.return_lot_id:
                line.lot_no = line.return_lot_id.name
            else:
                # Normal Invoice: calculate from picking
                lot_ids = line.get_lot_ids()
                line.lot_no = ', '.join(lot_ids.mapped('name'))

    @api.depends('product_id', 'quantity')
    def _compute_onhand_qty_by_lot(self):
        for line in self:
            if line.product_id and line.product_id.tracking == 'lot':
                line.onhand_qty_by_lot = line.quantity
            else:
                line.onhand_qty_by_lot = 0.0

    def get_lot_ids(self):
        picking_ids = self.move_id.ref_picking_ids
        lot_ids = self.env['stock.lot']

        for picking in picking_ids:
            line_id = picking.move_ids_without_package.filtered(
                lambda x: x.product_id == self.product_id and x.lot_ids
            )
            lot_ids |= line_id.lot_ids

        return lot_ids

    