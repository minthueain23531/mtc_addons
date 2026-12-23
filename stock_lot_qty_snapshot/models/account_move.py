# -*- coding: utf-8 -*-

from odoo import models,api


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)

        for move in moves:
            if move.move_type == "out_invoice" and move.ref_picking_ids:
                move.invoice_line_ids._sync_lot_qty_snapshots()

            elif move.move_type == "out_refund" and move.stock_picking_id:
                move.invoice_line_ids._sync_lot_qty_snapshots()

        return moves

    def write(self, vals):
        res = super().write(vals)

        for move in self:
            if move.move_type == "out_invoice":
                if "ref_picking_ids" in vals:
                    move.invoice_line_ids._sync_lot_qty_snapshots()

            elif move.move_type == "out_refund":
                if "stock_picking_id" in vals:
                    move.invoice_line_ids._sync_lot_qty_snapshots()

        return res
