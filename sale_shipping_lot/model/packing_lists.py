# -*- coding: utf-8 -*-
from odoo import models, fields, api, _, Command
from odoo.exceptions import ValidationError, UserError
from datetime import date, datetime, timedelta
from odoo.tools import float_compare

class PackingList(models.Model):
    _inherit='packing.lists'

    note = fields.Text('Note.', tracking=True)

class PackingListsLine(models.Model):
    _inherit = 'packing.lists.line'

    reserve_lot_ids = fields.Many2many('stock.lot', 'reserve_lot_rel', 'reserve_id', 'lot_id', string="Lot Serial", copy=False)
    onhand_qty_by_lot = fields.Float(string='On hand by Lot', digits='Product Unit of Measure',
                                     compute='_compute_onhand_qty_by_lot', store=True)
    org_lot_ids = fields.Many2many('stock.lot', 'org_lot_rel', 'org_packing_id', 'lot_id', string="Lot Serial", copy=False)

    def get_not_allow_packing_qty(self):
        return super().get_not_allow_packing_qty() or self.reserve_lot_ids

    @api.depends('reserve_lot_ids')
    def set_not_allow_packing_qty(self):
        return super().set_not_allow_packing_qty()

    @api.depends('reserve_lot_ids', 'reserve_lot_ids.product_id')
    def _compute_onhand_qty_by_lot(self):
        for line in self:
            line.onhand_qty_by_lot = sum(
                line.reserve_lot_ids.mapped('product_qty')
            )