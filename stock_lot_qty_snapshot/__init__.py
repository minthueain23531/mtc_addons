# -*- coding: utf-8 -*-

from . import models


def post_init_hook(env):
    sale_lines = env["sale.order.line"].search([("reserve_lot_ids", "!=", False)])
    sale_lines._sync_reserve_lot_qty_snapshots()

    packing_lines = env["packing.lists.line"].search([("reserve_lot_ids", "!=", False)])
    packing_lines._sync_reserve_lot_qty_snapshots()

    move_lines = env["account.move.line"].search([("product_id", "!=", False)])
    move_lines = move_lines.filtered(lambda line: line._get_lot_snapshot_lot_ids())
    move_lines._sync_lot_qty_snapshots()

    stock_moves = env["stock.move"].search([("product_id", "!=", False)])
    stock_moves = stock_moves.filtered(lambda move: move._get_lot_snapshot_lot_ids())
    stock_moves._sync_lot_qty_snapshots()
