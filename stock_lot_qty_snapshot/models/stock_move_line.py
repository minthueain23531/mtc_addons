# -*- coding: utf-8 -*-
from odoo import api, models,_
from odoo.exceptions import UserError, ValidationError

class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    @api.model_create_multi
    def create(self, vals_list):
        move_lines = super().create(vals_list)
        move_lines.move_id._sync_lot_qty_snapshots()
        return move_lines

    def write(self, vals):
        moves = self.move_id
        res = super().write(vals)
        if {
            "lot_id",
            "quantity",
            "move_id",
            "product_id",
            "location_id",
            "location_dest_id",
            "company_id",
        } & set(vals):
            (moves | self.move_id)._sync_lot_qty_snapshots()
        return res

    def unlink(self):
        moves = self.move_id
        res = super().unlink()
        moves._sync_lot_qty_snapshots()
        return res

    @api.constrains("lot_id", "move_id")
    def _check_return_lot(self):
        for line in self:
            move = line.move_id

            if not move.origin_returned_move_id:
                continue

            if not line.lot_id:
                continue

            allowed_lots = (
                move.origin_returned_move_id.move_line_ids
                .filtered(lambda ml: ml.lot_id)
                .mapped("lot_id")
            )

            if line.lot_id not in allowed_lots:
                raise ValidationError(_(
                    "Lot/Serial Number %s is not allowed for this return.\n\n"
                    "Only Lot/Serial Numbers from the original Delivery Order "
                    "can be used."
                ) % line.lot_id.display_name)
